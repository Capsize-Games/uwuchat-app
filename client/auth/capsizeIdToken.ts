import type { OidcDiscovery } from "./capsizeOidc";

function decodePart(value: string): Record<string, unknown> {
  const normalized = value.replace(/-/g, "+").replace(/_/g, "/");
  const padded = normalized + "=".repeat((4 - normalized.length % 4) % 4);
  const bytes = Uint8Array.from(atob(padded), (char) => char.charCodeAt(0));
  return JSON.parse(new TextDecoder().decode(bytes)) as Record<string, unknown>;
}

function tokenParts(token: string): [string, string, string] {
  const parts = token.split(".");
  if (parts.length !== 3 || parts.some((part) => !part)) {
    throw new Error("Capsize returned an invalid identity token");
  }
  return [parts[0], parts[1], parts[2]];
}

async function signingKey(uri: string, kid: string): Promise<CryptoKey> {
  const response = await fetch(uri, { cache: "no-store", redirect: "error" });
  if (!response.ok) throw new Error("Capsize signing keys are unavailable");
  const body = await response.json() as { keys?: Array<JsonWebKey & { kid?: string }> };
  const jwk = body.keys?.find((item) => item.kid === kid);
  if (
    !jwk || jwk.kty !== "RSA"
    || (jwk.use !== undefined && jwk.use !== "sig")
    || (jwk.alg !== undefined && jwk.alg !== "RS256")
  ) {
    throw new Error("Capsize identity signing key was not found");
  }
  return crypto.subtle.importKey(
    "jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" },
    false, ["verify"],
  );
}

async function signatureIsValid(
  key: CryptoKey, signingInput: string, signature: string,
): Promise<boolean> {
  const normalized = signature.replace(/-/g, "+").replace(/_/g, "/");
  const padded = normalized + "=".repeat((4 - normalized.length % 4) % 4);
  const bytes = Uint8Array.from(atob(padded), (char) => char.charCodeAt(0));
  return crypto.subtle.verify(
    "RSASSA-PKCS1-v1_5", key, bytes, new TextEncoder().encode(signingInput),
  );
}

export async function verifyIdToken(
  token: string, discovery: OidcDiscovery, clientId: string, nonce: string,
): Promise<Record<string, unknown>> {
  const [headerPart, payloadPart, signature] = tokenParts(token);
  const header = decodePart(headerPart);
  const claims = decodePart(payloadPart);
  const kid = requiredKeyId(header);
  const key = await signingKey(discovery.jwks_uri, kid);
  const input = `${headerPart}.${payloadPart}`;
  const valid = await signatureIsValid(key, input, signature);
  assertIdClaims(claims, discovery.issuer, clientId, nonce, valid);
  return claims;
}

export async function verifyAccessTokenBinding(
  token: string, discovery: OidcDiscovery, clientId: string,
  audience: string, subject: string, requiredScope: string,
): Promise<void> {
  const [headerPart, payloadPart, signature] = tokenParts(token);
  const header = decodePart(headerPart);
  const claims = decodePart(payloadPart);
  if (header.alg !== "RS256" || header.typ !== "at+jwt") {
    throw new Error("Capsize access token is not supported");
  }
  const key = await signingKey(discovery.jwks_uri, requiredKeyId(header));
  const valid = await signatureIsValid(key, `${headerPart}.${payloadPart}`, signature);
  assertAccessClaims(claims, discovery, clientId, audience, subject, requiredScope, valid);
}

function assertAccessClaims(
  claims: Record<string, unknown>, discovery: OidcDiscovery,
  clientId: string, audience: string, subject: string,
  requiredScope: string, signatureValid: boolean,
): void {
  const now = Math.floor(Date.now() / 1000);
  const scopes = typeof claims.scope === "string" ? claims.scope.split(/\s+/) : [];
  const timesValid = typeof claims.exp === "number" && claims.exp > now
    && typeof claims.iat === "number" && claims.iat <= now + 60
    && claims.iat >= now - 60 * 60;
  if (
    !signatureValid || claims.iss !== discovery.issuer
    || claims.aud !== audience || claims.client_id !== clientId
    || claims.sub !== subject || !scopes.includes(requiredScope)
    || !timesValid
  ) throw new Error("Capsize access token could not be verified");
}

function requiredKeyId(header: Record<string, unknown>): string {
  if (header.alg !== "RS256" || typeof header.kid !== "string") {
    throw new Error("Capsize identity signature is not supported");
  }
  return header.kid;
}

function validAudience(value: unknown, clientId: string): boolean {
  return value === clientId
    || (Array.isArray(value) && value.length === 1 && value[0] === clientId);
}

function assertIdClaims(
  claims: Record<string, unknown>, issuer: string, clientId: string,
  nonce: string, signatureValid: boolean,
): void {
  const now = Math.floor(Date.now() / 1000);
  if (!signatureValid || claims.iss !== issuer) throw new Error("Capsize identity token could not be verified");
  if (!validAudience(claims.aud, clientId) || claims.nonce !== nonce) {
    throw new Error("Capsize identity token could not be verified");
  }
  if (!validSubject(claims.sub) || !validTimes(claims, now)) {
    throw new Error("Capsize identity token could not be verified");
  }
}

function validSubject(value: unknown): boolean {
  return typeof value === "string" && value.length > 0 && value.length <= 255;
}

function validTimes(claims: Record<string, unknown>, now: number): boolean {
  if (typeof claims.exp !== "number" || typeof claims.iat !== "number") {
    return false;
  }
  return claims.exp > now && claims.iat <= now + 60
    && claims.iat >= now - 10 * 60 && claims.exp - claims.iat <= 10 * 60;
}
