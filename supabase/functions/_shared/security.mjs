export function validSha256Hex(value) {
  return typeof value === "string" && /^[0-9a-f]{64}$/i.test(value);
}

export async function matchesCredential(provided, expectedHash) {
  if (
    typeof provided !== "string" ||
    provided.length < 32 ||
    provided.length > 256 ||
    !validSha256Hex(expectedHash)
  ) {
    return false;
  }
  const digest = new Uint8Array(
    await crypto.subtle.digest("SHA-256", new TextEncoder().encode(provided)),
  );
  let mismatch = 0;
  for (let index = 0; index < digest.length; index += 1) {
    mismatch |= digest[index] ^ Number.parseInt(expectedHash.slice(index * 2, index * 2 + 2), 16);
  }
  return mismatch === 0;
}

export function jsonResponse(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
    },
  });
}
