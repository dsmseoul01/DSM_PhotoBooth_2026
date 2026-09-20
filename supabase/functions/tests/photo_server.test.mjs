import assert from "node:assert/strict";
import { test } from "node:test";

import { matchesCredential } from "../_shared/security.mjs";
import { createPhotoUploadHandler, MAX_JPEG_BYTES } from "../photo-upload/handler.mjs";
import { createPhotoCleanupHandler } from "../photo-cleanup/handler.mjs";

// Valid 2x2 JPEG generated with Pillow; no session or attendee image is used.
const SAMPLE_JPEG = Buffer.from(
  "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAACAAIDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwAooorYyP/Z",
  "base64",
);
const DEVICE_KEY = "a-long-random-test-only-device-credential";
const OBJECT_ID = "6cdb1ceb-4e17-4cb2-83ea-c5243aa02e0c";
const OBJECT_PATH = `downloads/${OBJECT_ID}.jpg`;

function uploadRequest(key = DEVICE_KEY, body = SAMPLE_JPEG, contentType = "image/jpeg") {
  return new Request("https://example.invalid/functions/v1/photo-upload", {
    method: "POST",
    headers: { "X-PhotoBooth-Key": key, "Content-Type": contentType },
    body,
  });
}

function uploadFixture(overrides = {}) {
  const calls = { uploaded: [], removed: [], quota: 0, signed: 0, logs: [] };
  const handler = createPhotoUploadHandler({
    verifyCredential: async (key) => key === DEVICE_KEY,
    consumeQuota: async () => { calls.quota += 1; return true; },
    uploadObject: async (path, bytes) => calls.uploaded.push([path, bytes]),
    createSignedUrl: async () => {
      calls.signed += 1;
      return "https://example.invalid/storage/v1/object/sign/photo-results/test?token=PRIVATE";
    },
    removeObject: async (path) => calls.removed.push(path),
    now: () => new Date("2026-09-20T00:00:00Z"),
    newId: () => OBJECT_ID,
    log: (...args) => calls.logs.push(args),
    ...overrides,
  });
  return { handler, calls };
}

test("device credential is compared against a SHA-256 digest", async () => {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(DEVICE_KEY));
  const hash = Buffer.from(digest).toString("hex");
  assert.equal(await matchesCredential(DEVICE_KEY, hash), true);
  assert.equal(await matchesCredential(DEVICE_KEY + "x", hash), false);
  assert.equal(await matchesCredential("short", hash), false);
});

test("upload stores only a UUID JPEG and returns a 24h signed URL", async () => {
  const { handler, calls } = uploadFixture();
  const response = await handler(uploadRequest());
  assert.equal(response.status, 201);
  const result = await response.json();
  assert.equal(result.object_id, OBJECT_ID);
  assert.equal(result.expires_at, "2026-09-21T00:00:00.000Z");
  assert.match(result.download_url, /token=PRIVATE/);
  assert.equal(response.headers.get("Cache-Control"), "no-store");
  assert.equal(calls.uploaded[0][0], OBJECT_PATH);
  assert.deepEqual(Buffer.from(calls.uploaded[0][1]), SAMPLE_JPEG);
  assert.equal(calls.signed, 1);
  assert.ok(!JSON.stringify(calls.logs).includes("token=PRIVATE"));
  assert.ok(!JSON.stringify(calls.logs).includes(DEVICE_KEY));
});

test("bad key is rejected before quota and upload", async () => {
  const { handler, calls } = uploadFixture();
  const response = await handler(uploadRequest("wrong"));
  assert.equal(response.status, 401);
  assert.equal(calls.quota, 0);
  assert.equal(calls.uploaded.length, 0);
});

test("non-JPEG content, fake JPEG, and oversized body are rejected", async () => {
  const { handler, calls } = uploadFixture();
  assert.equal((await handler(uploadRequest(DEVICE_KEY, Buffer.from("hello"), "text/plain"))).status, 415);
  assert.equal((await handler(uploadRequest(DEVICE_KEY, Buffer.from("hello"), "image/jpeg"))).status, 415);
  assert.equal((await handler(uploadRequest(DEVICE_KEY, Buffer.alloc(MAX_JPEG_BYTES + 1), "image/jpeg"))).status, 413);
  assert.equal(calls.uploaded.length, 0);
});

test("rate limit and backend outage fail closed", async () => {
  const limited = uploadFixture({ consumeQuota: async () => false });
  assert.equal((await limited.handler(uploadRequest())).status, 429);
  const unavailable = uploadFixture({ consumeQuota: async () => { throw new Error("db"); } });
  assert.equal((await unavailable.handler(uploadRequest())).status, 503);
});

test("signed URL failure rolls back the stored object without leaking secrets", async () => {
  const { handler, calls } = uploadFixture({
    createSignedUrl: async () => { throw new Error("token=DO_NOT_LOG"); },
  });
  const response = await handler(uploadRequest());
  assert.equal(response.status, 502);
  assert.deepEqual(calls.removed, [OBJECT_PATH]);
  assert.ok(!JSON.stringify(calls.logs).includes("DO_NOT_LOG"));
});

test("cleanup rejects a bad credential and removes only expired UUID paths", async () => {
  const removed = [];
  const handler = createPhotoCleanupHandler({
    verifyCredential: async (key) => key === "valid-cleanup-key",
    listExpired: async () => [OBJECT_PATH],
    removeObjects: async (paths) => removed.push(...paths),
    pruneQuota: async () => {},
  });
  const url = "https://example.invalid/functions/v1/photo-cleanup";
  assert.equal((await handler(new Request(url, { method: "POST" }))).status, 401);
  assert.equal(removed.length, 0);
  const response = await handler(new Request(url, {
    method: "POST", headers: { "X-PhotoBooth-Cleanup-Key": "valid-cleanup-key" },
  }));
  assert.equal(response.status, 200);
  assert.deepEqual(removed, [OBJECT_PATH]);
});

test("cleanup failure leaves the object for the next scheduled retry", async () => {
  let attempts = 0;
  let present = true;
  const handler = createPhotoCleanupHandler({
    verifyCredential: async () => true,
    listExpired: async () => present ? [OBJECT_PATH] : [],
    removeObjects: async () => {
      attempts += 1;
      if (attempts === 1) throw new Error("transient storage error");
      present = false;
    },
    pruneQuota: async () => {},
  });
  const request = () => new Request("https://example.invalid/cleanup", { method: "POST" });
  assert.equal((await handler(request())).status, 502);
  assert.equal(present, true);
  assert.equal((await handler(request())).status, 200);
  assert.equal(present, false);
});

test("cleanup refuses unexpected paths rather than deleting unrelated files", async () => {
  let removed = false;
  const handler = createPhotoCleanupHandler({
    verifyCredential: async () => true,
    listExpired: async () => ["other/private.jpg"],
    removeObjects: async () => { removed = true; },
    pruneQuota: async () => {},
  });
  assert.equal((await handler(new Request("https://example.invalid", { method: "POST" }))).status, 502);
  assert.equal(removed, false);
});
