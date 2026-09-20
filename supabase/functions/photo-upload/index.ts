import { createClient } from "npm:@supabase/supabase-js@2";
import { matchesCredential, validSha256Hex, jsonResponse } from "../_shared/security.mjs";
import { createPhotoUploadHandler } from "./handler.mjs";

const bucket = "photo-results";
const expectedHash = Deno.env.get("PHOTOBOOTH_DEVICE_KEY_SHA256");
const projectUrl = Deno.env.get("SUPABASE_URL");
let adminKey: string | undefined;
try {
  adminKey = JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS") ?? "{}").default
    ?? Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
} catch {
  // A malformed server secret must fail closed.
}
const ready = Boolean(projectUrl && adminKey && validSha256Hex(expectedHash));
const admin = ready ? createClient(projectUrl!, adminKey!, {
  auth: { persistSession: false },
}) : null;

const handler = admin && createPhotoUploadHandler({
  verifyCredential: (key: string | null) => matchesCredential(key, expectedHash),
  consumeQuota: async () => {
    const { data, error } = await admin.rpc("consume_photo_upload_quota", {
      p_device_id: "event-kiosk",
    });
    if (error) throw error;
    return data === true;
  },
  uploadObject: async (path: string, bytes: Uint8Array) => {
    const { error } = await admin.storage.from(bucket).upload(path, bytes, {
      contentType: "image/jpeg",
      cacheControl: "60",
      upsert: false,
    });
    if (error) throw error;
  },
  createSignedUrl: async (path: string, seconds: number) => {
    const { data, error } = await admin.storage.from(bucket).createSignedUrl(
      path, seconds, { download: "DSM_PhotoBooth_2026.jpg" },
    );
    if (error) throw error;
    return data?.signedUrl;
  },
  removeObject: async (path: string) => {
    const { error } = await admin.storage.from(bucket).remove([path]);
    if (error) throw error;
  },
  log: (event: string, objectId?: string) =>
    console.info("photo-upload", event, objectId ?? ""),
});

Deno.serve((request) => {
  if (!handler) return jsonResponse(503, { error: "server_not_configured" });
  return handler(request);
});
