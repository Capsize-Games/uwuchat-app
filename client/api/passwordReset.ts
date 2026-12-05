const RESET_CONFIRM_URL = "/api/v1/auth/password-reset/confirm";

export class PasswordResetError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function confirmEmailPasswordReset(token: string, newPassword: string, acknowledgeHistoryLoss: boolean): Promise<void> {
  const response = await fetch(RESET_CONFIRM_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, new_password: newPassword, acknowledgement_history_loss: acknowledgeHistoryLoss }),
    cache: "no-store",
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({})) as { detail?: string };
    throw new PasswordResetError(response.status, body.detail || "Password reset failed.");
  }
}
