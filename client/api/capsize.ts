export interface CapsizeConfig {
  enabled: boolean;
  issuer: string;
  client_id: string;
  audience: string;
}

export interface CapsizeIdentityStatus {
  account_id: number;
  linked: boolean;
  encryption_available: boolean;
  dek_unlocked: boolean;
}

export interface UwuchatTokenPair {
  access_token: string;
  refresh_token: string;
  tenant_key: string;
  token_type: string;
}

export class CapsizeApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function jsonResponse<T>(response: Response): Promise<T> {
  if (response.ok) return response.json() as Promise<T>;
  const body = await response.json().catch(() => ({})) as {
    detail?: string;
    error?: string;
  };
  throw new CapsizeApiError(
    body.detail || body.error || "Capsize sign-in failed",
    response.status,
  );
}

function bearer(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
}

export async function getCapsizeConfig(): Promise<CapsizeConfig> {
  const response = await fetch("/api/v1/auth/capsize/config", {
    cache: "no-store",
  });
  return jsonResponse<CapsizeConfig>(response);
}

export async function getCapsizeIdentityStatus(
  accessToken: string,
): Promise<CapsizeIdentityStatus> {
  const response = await fetch("/api/v1/auth/capsize/identity/status", {
    headers: bearer(accessToken),
    cache: "no-store",
  });
  return jsonResponse<CapsizeIdentityStatus>(response);
}

export async function linkCapsizeIdentity(
  accessToken: string,
  password: string,
  uwuToken: string,
): Promise<{ linked: boolean; issuer: string }> {
  const response = await fetch("/api/v1/auth/capsize/link", {
    method: "POST",
    headers: { ...bearer(uwuToken), "Content-Type": "application/json" },
    cache: "no-store",
    body: JSON.stringify({ access_token: accessToken, current_password: password }),
  });
  return jsonResponse(response);
}

export async function unlinkCapsizeIdentity(
  password: string,
  uwuToken: string,
): Promise<{ linked: boolean }> {
  const response = await fetch("/api/v1/auth/capsize/link", {
    method: "DELETE",
    headers: { ...bearer(uwuToken), "Content-Type": "application/json" },
    cache: "no-store",
    body: JSON.stringify({ current_password: password }),
  });
  return jsonResponse(response);
}

export async function loginWithCapsize(
  accessToken: string,
): Promise<UwuchatTokenPair> {
  const response = await fetch("/api/v1/auth/capsize/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    cache: "no-store",
    body: JSON.stringify({ access_token: accessToken }),
  });
  return jsonResponse<UwuchatTokenPair>(response);
}

export async function unlockCapsizeLogin(
  lockedAccessToken: string,
  password: string,
): Promise<UwuchatTokenPair> {
  const response = await fetch("/api/v1/auth/capsize/unlock", {
    method: "POST",
    headers: {
      ...bearer(lockedAccessToken),
      "Content-Type": "application/json",
    },
    cache: "no-store",
    body: JSON.stringify({ current_password: password }),
  });
  return jsonResponse<UwuchatTokenPair>(response);
}
