import { jsonResponse } from "../_shared/security.mjs";

const OBJECT_PATH = /^downloads\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}[.]jpg$/;

export function createPhotoCleanupHandler({
  verifyCredential,
  listExpired,
  removeObjects,
  pruneQuota,
  log = () => {},
  batchSize = 100,
  maxBatches = 20,
}) {
  return async (request) => {
    if (request.method !== "POST") {
      return jsonResponse(405, { error: "method_not_allowed" });
    }
    if (!await verifyCredential(request.headers.get("X-PhotoBooth-Cleanup-Key"))) {
      return jsonResponse(401, { error: "unauthorized" });
    }
    let deleted = 0;
    try {
      for (let batch = 0; batch < maxBatches; batch += 1) {
        const paths = await listExpired(batchSize);
        if (!Array.isArray(paths) || !paths.every((path) => OBJECT_PATH.test(path))) {
          throw new Error("unexpected object path");
        }
        if (paths.length === 0) break;
        await removeObjects(paths);
        deleted += paths.length;
        if (paths.length < batchSize) break;
      }
      await pruneQuota();
    } catch {
      // Failed objects remain in Storage and will be returned by the next run.
      log("cleanup_failed", deleted);
      return jsonResponse(502, { error: "cleanup_failed", deleted });
    }
    log("cleanup_succeeded", deleted);
    return jsonResponse(200, { deleted });
  };
}
