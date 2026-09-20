import { createClient } from "npm:@supabase/supabase-js@2";
import { matchesCredential, validSha256Hex, jsonResponse } from "../_shared/security.mjs";
import { createPhotoCleanupHandler } from "./handler.mjs";

const bucket = "photo-results";
const expectedHash = Deno.env.get("PHOTOBOOTH_CLEANUP_KEY_SHA256");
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

const handler = admin && createPhotoCleanupHandler({
  verifyCredential: (key: string | null) => matchesCredential(key, expectedHash),
  listExpired: async (limit: number) => {
    const { data, error } = await admin.rpc("list_expired_photo_results", {
      p_limit: limit,
    });
    if (error) throw error;
    return data.map((item: { name: string }) => item.name);
  },
  removeObjects: async (paths: string[]) => {
    const { error } = await admin.storage.from(bucket).remove(paths);
    if (error) throw error;
  },
  pruneQuota: async () => {
    const cutoff = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString();
    const { error } = await admin.from("photo_upload_rate_limits")
      .delete().lt("window_start", cutoff);
    if (error) throw error;
  },
  log: (event: string, count: number) =>
    console.info("photo-cleanup", event, count),
});

Deno.serve((request) => {
  if (!handler) return jsonResponse(503, { error: "server_not_configured" });
  return handler(request);
});
