import { getRequestHeaders } from "virtual:extensions";
import { BASE_URL } from "../types/api";

export interface RecoveryKeyStatus {
  enabled: boolean;
  created_at: string | null;
}

export interface RecoveryKeyResult {
  recovery_key: string;
  created_at: string;
}

export interface PasswordRecoveryResult {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
  tenant_key: string;
  recovery_key: string;
}

export class RecoveryKeyRequestError extends Error {
  readonly status: number;
  constructor(status: number) {
    super("Recovery key request failed.");
    this.status = status;
  }
}

async function authenticatedRequest<T>(
  path: string,
  method = "GET",
  body?: Record<string, string>,
): Promise<T> {
  const headers = { ...getRequestHeaders() };
  if (body) headers["Content-Type"] = "application/json";
  const response = await fetch(`${BASE_URL}/api/v1/auth/${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
  });
  if (!response.ok) throw new RecoveryKeyRequestError(response.status);
  return response.json() as Promise<T>;
}

async function publicRequest<T>(
  path: string,
  body: Record<string, string>,
): Promise<T> {
  const response = await fetch(`${BASE_URL}/api/v1/auth/${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
  });
  if (!response.ok) throw new RecoveryKeyRequestError(response.status);
  return response.json() as Promise<T>;
}

export function getRecoveryKeyStatus(): Promise<RecoveryKeyStatus> {
  return authenticatedRequest("recovery-key/status");
}

export function createRecoveryKey(
  currentPassword: string,
): Promise<RecoveryKeyResult> {
  return authenticatedRequest("recovery-key", "POST", {
    current_password: currentPassword,
  });
}

export function rotateRecoveryKey(
  currentPassword: string,
): Promise<RecoveryKeyResult> {
  return authenticatedRequest("recovery-key/rotate", "POST", {
    current_password: currentPassword,
  });
}

export function revokeRecoveryKey(currentPassword: string): Promise<void> {
  return authenticatedRequest("recovery-key", "DELETE", {
    current_password: currentPassword,
  });
}

export function recoverPassword(
  email: string,
  recoveryKey: string,
  newPassword: string,
): Promise<PasswordRecoveryResult> {
  return publicRequest(
    "password-reset/recovery",
    { email, recovery_key: recoveryKey, new_password: newPassword },
  );
}
