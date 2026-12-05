import { beforeEach, describe, expect, it, vi } from "vitest";

const { getRequestHeaders } = vi.hoisted(() => ({
  getRequestHeaders: vi.fn(() => ({
    Authorization: "Bearer token-value",
  })),
}));
vi.mock("virtual:extensions", () => ({ getRequestHeaders }));

import { getLocalDataInfo, restoreBackup } from "./localData";

describe("your data API", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  it("reads the data folder with the sign-in header", async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response(
        JSON.stringify({
          data_dir: "/home/person/uwuchat/data",
          log_path: null,
        }),
        { status: 200 },
      ),
    );
    const info = await getLocalDataInfo();
    expect(info.data_dir).toBe("/home/person/uwuchat/data");
    const [url, options] = vi.mocked(fetch).mock.calls[0];
    expect(String(url)).toContain("/api/v1/uwuchat/local-data/info");
    expect(options?.headers).toMatchObject({
      Authorization: "Bearer token-value",
    });
  });

  it("sends the picked backup file as form data", async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response(
        JSON.stringify({
          restored: true,
          backup_created_at: "2026-11-01T00:00:00+00:00",
        }),
        { status: 200 },
      ),
    );
    const file = new File(["backup"], "uwuchat-backup.tar");
    const result = await restoreBackup(file);
    expect(result.restored).toBe(true);
    const [, options] = vi.mocked(fetch).mock.calls[0];
    expect(options?.body).toBeInstanceOf(FormData);
  });
});
