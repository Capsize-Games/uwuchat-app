import type { CapsizeConfig } from "../api/capsize";
import { verifyAccessTokenBinding, verifyIdToken } from "./capsizeIdToken";

const PENDING_KEY = "uwuchat_capsize_oidc_pending";
const CALLBACK_PATH = "/auth/capsize/callback";
const MAX_PENDING_AGE_MS = 10 * 60 * 1000;

export type CapsizeFlow = "login" | "link";

export interface OidcDiscovery {
  issuer: string;
  authorization_endpoint: string;
  token_endpoint: string;
  jwks_uri: string;
}

interface PendingAuth {
  state: string;
  nonce: string;
  verifier: string;
  flow: CapsizeFlow;
  returnTo: string;
  createdAt: number;
}

export interface CompletedCapsizeAuthorization {
  flow: CapsizeFlow;
  returnTo: string;
  accessToken: string;
}

export function base64Url(bytes: Uint8Array): string {
  let binary = "";
  bytes.forEach((byte) => { binary += String.fromCharCode(byte); });
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

function randomValue(): string {
  return base64Url(crypto.getRandomValues(new Uint8Array(32)));
}

async function challengeFor(verifier: string): Promise<string> {
  const data = new TextEncoder().encode(verifier);
  const digest = await crypto.subtle.digest("SHA-256", data);
  return base64Url(new Uint8Array(digest));
}

function safeReturnTo(value: string): string {
  const url = new URL(value || "/", window.location.origin);
  return url.origin === window.location.origin
    ? `${url.pathname}${url.search}${url.hash}`
    : "/";
}

function validateIssuerUrl(value: string): URL {
  const issuer = new URL(value);
  const loopback = ["localhost", "127.0.0.1", "::1", "[::1]"].includes(issuer.hostname);
  if (issuer.username || issuer.password || issuer.search || issuer.hash) {
    throw new Error("Capsize sign-in issuer is invalid");
  }
  if (issuer.protocol !== "https:" && !(issuer.protocol === "http:" && loopback)) {
    throw new Error("Capsize sign-in requires a trusted secure issuer");
  }
  return issuer;
}

function trustedEndpoint(value: string, issuer: URL): string {
  const endpoint = new URL(value);
  if (
    endpoint.origin !== issuer.origin || endpoint.username || endpoint.password
    || endpoint.search || endpoint.hash
  ) {
    throw new Error("Capsize returned an untrusted sign-in endpoint");
  }
  return endpoint.toString();
}

export async function discover(config: CapsizeConfig): Promise<OidcDiscovery> {
  const issuer = validateConfig(config);
  const metadata = await fetchDiscovery(issuer);
  return validateDiscovery(metadata, issuer, config.issuer);
}

function validateConfig(config: CapsizeConfig): URL {
  if (!config.enabled || !config.issuer || !config.client_id) {
    throw new Error("Capsize sign-in is unavailable");
  }
  return validateIssuerUrl(config.issuer);
}

async function fetchDiscovery(issuer: URL): Promise<Record<string, unknown>> {
  const url = `${issuer.toString().replace(/\/$/, "")}/.well-known/openid-configuration`;
  const response = await fetch(url, { cache: "no-store", redirect: "error" });
  if (!response.ok) throw new Error("Capsize sign-in is unavailable");
  return response.json() as Promise<Record<string, unknown>>;
}

function validateDiscovery(
  raw: Record<string, unknown>, issuer: URL, expectedIssuer: string,
): OidcDiscovery {
  if (raw.issuer !== expectedIssuer) {
    throw new Error("Capsize returned an unexpected issuer");
  }
  return {
    issuer: expectedIssuer,
    authorization_endpoint: trustedEndpoint(requiredEndpoint(raw.authorization_endpoint), issuer),
    token_endpoint: trustedEndpoint(requiredEndpoint(raw.token_endpoint), issuer),
    jwks_uri: trustedEndpoint(requiredEndpoint(raw.jwks_uri), issuer),
  };
}

function requiredEndpoint(value: unknown): string {
  if (typeof value !== "string" || !value.trim()) {
    throw new Error("Capsize sign-in metadata is incomplete");
  }
  return value;
}

export async function beginCapsizeAuthorization(
  config: CapsizeConfig, flow: CapsizeFlow, returnTo = "/",
): Promise<void> {
  const discovery = await discover(config);
  const pending = newPending(flow, returnTo);
  sessionStorage.setItem(PENDING_KEY, JSON.stringify(pending));
  const challenge = await challengeFor(pending.verifier);
  window.location.assign(buildAuthorizationUrl(discovery, config, pending, challenge));
}

function newPending(flow: CapsizeFlow, returnTo: string): PendingAuth {
  return {
    state: randomValue(), nonce: randomValue(), verifier: randomValue(),
    flow, returnTo: safeReturnTo(returnTo), createdAt: Date.now(),
  };
}

function buildAuthorizationUrl(
  discovery: OidcDiscovery, config: CapsizeConfig,
  pending: PendingAuth, challenge: string,
): string {
  const params = new URLSearchParams({
    response_type: "code", client_id: config.client_id,
    redirect_uri: `${window.location.origin}${CALLBACK_PATH}`,
    scope: pending.flow === "link"
      ? "openid profile uwuchat:link" : "openid profile uwuchat:chat",
    state: pending.state, nonce: pending.nonce,
    code_challenge: challenge, code_challenge_method: "S256",
  });
  return `${discovery.authorization_endpoint}?${params}`;
}

function parsePending(raw: string): PendingAuth {
  const pending = JSON.parse(raw) as PendingAuth;
  if (
    !isRandomValue(pending.state) || !isRandomValue(pending.nonce)
    || !isRandomValue(pending.verifier) || typeof pending.createdAt !== "number"
    || !["login", "link"].includes(pending.flow)
  ) throw new Error("Capsize sign-in state is invalid");
  return pending;
}

function isRandomValue(value: unknown): value is string {
  return typeof value === "string" && /^[A-Za-z0-9_-]{43}$/.test(value);
}

function consumePending(state: string | null): PendingAuth {
  const raw = sessionStorage.getItem(PENDING_KEY);
  sessionStorage.removeItem(PENDING_KEY);
  if (!raw || !state) throw new Error("Capsize sign-in state is missing");
  let pending: PendingAuth;
  try { pending = parsePending(raw); } catch {
    throw new Error("Capsize sign-in state is invalid");
  }
  const age = Date.now() - pending.createdAt;
  if (pending.state !== state || age < 0 || age > MAX_PENDING_AGE_MS) {
    throw new Error("Capsize sign-in state is invalid or expired");
  }
  return pending;
}

export async function completeCapsizeAuthorization(
  config: CapsizeConfig, search: string,
): Promise<CompletedCapsizeAuthorization> {
  const params = new URLSearchParams(search);
  window.history.replaceState({}, document.title, CALLBACK_PATH);
  const pending = consumePending(params.get("state"));
  if (params.has("error")) throw new Error("Capsize sign-in was cancelled");
  const code = params.get("code");
  if (!code) throw new Error("Capsize did not return an authorization code");
  const discovery = await discover(config);
  return exchangeCode(code, pending, discovery, config);
}

async function exchangeCode(
  code: string, pending: PendingAuth,
  discovery: OidcDiscovery, config: CapsizeConfig,
): Promise<CompletedCapsizeAuthorization> {
  const response = await fetch(discovery.token_endpoint, {
    method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
    cache: "no-store", redirect: "error",
    body: tokenForm(code, pending, config.client_id),
  });
  if (!response.ok) throw new Error("Capsize sign-in could not be completed");
  const tokens = await response.json() as { access_token?: string; id_token?: string };
  if (!tokens.access_token) throw new Error("Capsize access token is missing");
  const identity = await verifyIdToken(
    tokens.id_token || "", discovery, config.client_id, pending.nonce,
  );
  const requiredScope = pending.flow === "link" ? "uwuchat:link" : "uwuchat:chat";
  await verifyAccessTokenBinding(
    tokens.access_token, discovery, config.client_id, config.audience,
    String(identity.sub), requiredScope,
  );
  return { flow: pending.flow, returnTo: safeReturnTo(pending.returnTo), accessToken: tokens.access_token };
}

function tokenForm(code: string, pending: PendingAuth, clientId: string): URLSearchParams {
  return new URLSearchParams({
    grant_type: "authorization_code", client_id: clientId,
    redirect_uri: `${window.location.origin}${CALLBACK_PATH}`,
    code, code_verifier: pending.verifier,
  });
}
