import { beforeEach, describe, expect, it, vi } from "vitest";
import { verifyAccessTokenBinding, verifyIdToken } from "./capsizeIdToken";
import { discover, type OidcDiscovery } from "./capsizeOidc";

const issuer = "https://identity.example.test";
const clientId = "uwuchat-web";
const nonce = "nonce-value";
const discovery: OidcDiscovery = {
  issuer,
  authorization_endpoint: `${issuer}/oauth/authorize`,
  token_endpoint: `${issuer}/oauth/token`,
  jwks_uri: `${issuer}/.well-known/jwks.json`,
};

function encode(value: unknown): string {
  const bytes = new TextEncoder().encode(JSON.stringify(value));
  let binary = "";
  bytes.forEach((byte) => { binary += String.fromCharCode(byte); });
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

async function signedToken(
  privateKey: CryptoKey,
  claims: Record<string, unknown>,
  tokenType?: string,
): Promise<string> {
  const header = encode({
    alg: "RS256", kid: "test-key", ...(tokenType ? { typ: tokenType } : {}),
  });
  const payload = encode(claims);
  const input = `${header}.${payload}`;
  const signature = await crypto.subtle.sign(
    "RSASSA-PKCS1-v1_5", privateKey, new TextEncoder().encode(input),
  );
  const encodedSignature = btoa(String.fromCharCode(...new Uint8Array(signature)))
    .replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
  return `${input}.${encodedSignature}`;
}

describe("Capsize ID token verification", () => {
  let privateKey: CryptoKey;
  let publicJwk: JsonWebKey & { kid: string };

  beforeEach(async () => {
    const pair = await crypto.subtle.generateKey({
      name: "RSASSA-PKCS1-v1_5", modulusLength: 2048,
      publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256",
    }, true, ["sign", "verify"]);
    privateKey = pair.privateKey;
    publicJwk = {
      ...await crypto.subtle.exportKey("jwk", pair.publicKey), kid: "test-key",
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: true, json: async () => ({ keys: [publicJwk] }),
    }));
  });

  it("accepts a correctly signed token for this issuer, client, nonce, and time", async () => {
    const now = Math.floor(Date.now() / 1000);
    const token = await signedToken(privateKey, {
      iss: issuer, aud: clientId, sub: "opaque-subject", nonce,
      iat: now, exp: now + 300,
    });
    await expect(verifyIdToken(token, discovery, clientId, nonce))
      .resolves.toMatchObject({ sub: "opaque-subject" });
  });

  it("rejects a token whose signature was changed", async () => {
    const now = Math.floor(Date.now() / 1000);
    const token = await signedToken(privateKey, {
      iss: issuer, aud: clientId, sub: "opaque-subject", nonce,
      iat: now, exp: now + 300,
    });
    const [header, payload, signature] = token.split(".");
    const altered = `${header}.${payload}.${signature[0] === "A" ? "B" : "A"}${signature.slice(1)}`;
    await expect(verifyIdToken(altered, discovery, clientId, nonce)).rejects.toThrow();
  });

  it.each([
    ["issuer", { iss: "https://other.example.test" }],
    ["audience", { aud: "another-client" }],
    ["nonce", { nonce: "different-nonce" }],
    ["expiry", { exp: 1 }],
  ])("rejects a token with an invalid %s", async (_label, changed) => {
    const now = Math.floor(Date.now() / 1000);
    const token = await signedToken(privateKey, {
      iss: issuer, aud: clientId, sub: "opaque-subject", nonce,
      iat: now, exp: now + 300, ...changed,
    });
    await expect(verifyIdToken(token, discovery, clientId, nonce)).rejects.toThrow();
  });

  it("requires the access token to match the signed ID-token subject", async () => {
    const now = Math.floor(Date.now() / 1000);
    const token = await signedToken(privateKey, {
      iss: issuer, aud: "capsize-service", client_id: clientId,
      sub: "another-subject", scope: "openid uwuchat:chat",
      iat: now, exp: now + 300,
    }, "at+jwt");
    await expect(verifyAccessTokenBinding(
      token, discovery, clientId, "capsize-service", "expected-subject", "uwuchat:chat",
    )).rejects.toThrow("access token could not be verified");
  });

  it("accepts a scoped access token bound to the ID-token subject", async () => {
    const now = Math.floor(Date.now() / 1000);
    const token = await signedToken(privateKey, {
      iss: issuer, aud: "capsize-service", client_id: clientId,
      sub: "expected-subject", scope: "openid uwuchat:chat",
      iat: now, exp: now + 300,
    }, "at+jwt");
    await expect(verifyAccessTokenBinding(
      token, discovery, clientId, "capsize-service", "expected-subject", "uwuchat:chat",
    )).resolves.toBeUndefined();
  });
});

describe("Capsize discovery validation", () => {
  const config = {
    enabled: true,
    issuer: "https://identity.example.test",
    client_id: "uwuchat-web",
    audience: "capsize-service",
  };

  it("accepts same-issuer OIDC endpoints", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        issuer: config.issuer,
        authorization_endpoint: `${config.issuer}/oauth/authorize`,
        token_endpoint: `${config.issuer}/oauth/token`,
        jwks_uri: `${config.issuer}/.well-known/jwks.json`,
      }),
    }));
    await expect(discover(config)).resolves.toMatchObject({
      issuer: config.issuer,
      token_endpoint: `${config.issuer}/oauth/token`,
    });
  });

  it("rejects discovery endpoints on another origin", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        issuer: config.issuer,
        authorization_endpoint: "https://attacker.example/oauth/authorize",
        token_endpoint: `${config.issuer}/oauth/token`,
        jwks_uri: `${config.issuer}/.well-known/jwks.json`,
      }),
    }));
    await expect(discover(config)).rejects.toThrow("untrusted sign-in endpoint");
  });
});
