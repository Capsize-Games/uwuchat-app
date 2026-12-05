import { describe, expect, it, vi } from "vitest";
import { confirmEmailPasswordReset } from "./passwordReset";

describe("email password reset confirmation", () => {
  it("sends explicit history-loss acknowledgement in the body", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);
    await confirmEmailPasswordReset("opaque-token", "new-password", true);
    const [url, options] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/auth/password-reset/confirm");
    expect(JSON.parse(String(options.body))).toEqual({ token: "opaque-token", new_password: "new-password", acknowledgement_history_loss: true });
    expect(String(url)).not.toContain("opaque-token");
  });

  it("surfaces the server acknowledgement requirement without consuming client state", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "Acknowledge history loss." }), { status: 409 })));
    await expect(confirmEmailPasswordReset("token", "password", false)).rejects.toThrow("Acknowledge history loss.");
  });
});
