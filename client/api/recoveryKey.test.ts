import { beforeEach, describe, expect, it, vi } from "vitest";

const { getRequestHeaders } = vi.hoisted(() => ({
  getRequestHeaders: vi.fn(() => ({ Authorization: "Bearer test-token" })),
}));
vi.mock("virtual:extensions", () => ({ getRequestHeaders }));

import { createRecoveryKey, recoverPassword } from "./recoveryKey";

describe("recovery key API", () => {
  beforeEach(() => { vi.stubGlobal("fetch", vi.fn()); });

  it("sends current password with authenticated create request", async () => {
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify({ recovery_key: "secret-once", created_at: "2026-10-04" }), { status: 201 }));
    await createRecoveryKey("current-password");
    const [url, options] = vi.mocked(fetch).mock.calls[0];
    expect(String(url)).toContain("/api/v1/auth/recovery-key");
    expect(options?.headers).toMatchObject({ Authorization: "Bearer test-token" });
    expect(JSON.parse(String(options?.body))).toEqual({ current_password: "current-password" });
  });

  it("sends recovery credentials only in the request body", async () => {
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify({ recovery_key: "replacement" }), { status: 200 }));
    await recoverPassword("person@example.test", "old-secret", "new-password");
    const [url, options] = vi.mocked(fetch).mock.calls[0];
    expect(String(url)).not.toContain("old-secret");
    expect(options?.headers).toMatchObject({ "Content-Type": "application/json" });
    expect(options?.headers).not.toHaveProperty("Authorization");
    expect(JSON.parse(String(options?.body))).toEqual({ email: "person@example.test", recovery_key: "old-secret", new_password: "new-password" });
  });
});
