import { jsonResponse } from "../_shared/security.mjs";

export const MAX_JPEG_BYTES = 6 * 1024 * 1024;
export const SIGNED_URL_SECONDS = 24 * 60 * 60;

class BodyTooLarge extends Error {}

async function readBoundedBody(body, maximum) {
  if (body === null) return new Uint8Array();
  const reader = body.getReader();
  const chunks = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > maximum) {
        await reader.cancel();
        throw new BodyTooLarge();
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return bytes;
}

function looksLikeJpeg(bytes) {
  if (
    bytes.length < 16 || bytes[0] !== 0xff || bytes[1] !== 0xd8 ||
    bytes[bytes.length - 2] !== 0xff || bytes[bytes.length - 1] !== 0xd9
  ) return false;
  // Check the JPEG marker structure without decoding pixels in the Edge worker.
  let offset = 2;
  let foundFrame = false;
  while (offset < bytes.length - 2) {
    if (bytes[offset++] !== 0xff) return false;
    while (bytes[offset] === 0xff) offset += 1;
    const marker = bytes[offset++];
    if (marker === 0xda) return foundFrame && offset + 2 < bytes.length;
    if (marker === 0xd9 || marker === 0xd8 || (marker >= 0xd0 && marker <= 0xd7)) {
      return false;
    }
    if (offset + 2 > bytes.length) return false;
    const length = (bytes[offset] << 8) | bytes[offset + 1];
    if (length < 2 || offset + length > bytes.length) return false;
    if (marker >= 0xc0 && marker <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(marker)) {
      if (length < 7) return false;
      const height = (bytes[offset + 3] << 8) | bytes[offset + 4];
      const width = (bytes[offset + 5] << 8) | bytes[offset + 6];
      if (width === 0 || height === 0) return false;
      foundFrame = true;
    }
    offset += length;
  }
  return false;
}

export function createPhotoUploadHandler({
  verifyCredential,
  consumeQuota,
  uploadObject,
  createSignedUrl,
  removeObject,
  now = () => new Date(),
  newId = () => crypto.randomUUID(),
  log = () => {},
}) {
  return async (request) => {
    if (request.method !== "POST") {
      return jsonResponse(405, { error: "method_not_allowed" });
    }
    if (!await verifyCredential(request.headers.get("X-PhotoBooth-Key"))) {
      return jsonResponse(401, { error: "unauthorized" });
    }
    if (request.headers.get("Content-Type")?.split(";")[0].trim().toLowerCase() !== "image/jpeg") {
      return jsonResponse(415, { error: "jpeg_required" });
    }
    const declaredLength = request.headers.get("Content-Length");
    if (declaredLength !== null) {
      if (!/^\d+$/.test(declaredLength)) {
        return jsonResponse(400, { error: "invalid_content_length" });
      }
      if (Number(declaredLength) > MAX_JPEG_BYTES) {
        return jsonResponse(413, { error: "image_too_large" });
      }
    }
    try {
      if (!await consumeQuota()) {
        return jsonResponse(429, { error: "rate_limited" });
      }
    } catch {
      log("quota_unavailable");
      return jsonResponse(503, { error: "temporarily_unavailable" });
    }

    let bytes;
    try {
      bytes = await readBoundedBody(request.body, MAX_JPEG_BYTES);
    } catch (error) {
      if (error instanceof BodyTooLarge) {
        return jsonResponse(413, { error: "image_too_large" });
      }
      log("body_read_failed");
      return jsonResponse(400, { error: "invalid_body" });
    }
    if (!looksLikeJpeg(bytes)) {
      return jsonResponse(415, { error: "invalid_jpeg" });
    }

    const objectId = newId();
    const objectPath = `downloads/${objectId}.jpg`;
    try {
      await uploadObject(objectPath, bytes);
    } catch {
      log("storage_upload_failed", objectId);
      return jsonResponse(502, { error: "upload_failed" });
    }
    let downloadUrl;
    try {
      downloadUrl = await createSignedUrl(objectPath, SIGNED_URL_SECONDS);
      if (typeof downloadUrl !== "string" || !downloadUrl) {
        throw new Error("signed URL missing");
      }
    } catch {
      log("signed_url_failed", objectId);
      try {
        await removeObject(objectPath);
      } catch {
        // The hourly cleanup scans Storage metadata, including orphaned uploads.
        log("rollback_delete_failed", objectId);
      }
      return jsonResponse(502, { error: "download_link_failed" });
    }
    log("upload_succeeded", objectId);
    return jsonResponse(201, {
      download_url: downloadUrl,
      expires_at: new Date(now().getTime() + SIGNED_URL_SECONDS * 1000).toISOString(),
      object_id: objectId,
    });
  };
}
