import { beforeEach, describe, expect, it, vi } from "vitest";

const { getRequestHeaders } = vi.hoisted(() => ({
  getRequestHeaders: vi.fn(() => ({
    Authorization: "Bearer [REDACTED]",
  })),
}));
vi.mock("virtual:extensions", () => ({ getRequestHeaders }));

import {
  fetchGeneratedImageObjectUrl,
  generatedImagePath,
} from "./generatedImages";

describe("generatedImagePath", () => {
  it("builds the images route for a stored chat image", () => {
    expect(generatedImagePath("20240102/chat_11_ab12cd34.png")).toBe(
      "/api/v1/uwuchat/images/20240102/chat_11_ab12cd34.png",
    );
  });

  it.each([
    "chat_11_ab12cd34.png",
    "2024/chat_11_ab12cd34.png",
    "20240102/../chat_11_ab12cd34.png",
    "20240102/other.png",
    "20240102/chat_11_ab12cd34.jpg",
    "20240102/sub/chat_11_ab12cd34.png",
  ])("rejects unsafe image id %s", (bad) => {
    expect(generatedImagePath(bad)).toBeNull();
  });
});

describe("fetchGeneratedImageObjectUrl", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    // jsdom does not implement createObjectURL; install a stub.
    Object.defineProperty(URL, "createObjectURL", {
      value: vi.fn((_blob: Blob) => "blob:mock-1"),
      configurable: true,
    });
  });

  it("fetches bytes with auth and returns an object URL", async () => {
    const png = new Blob(["png"], { type: "image/png" });
    vi.mocked(fetch).mockResolvedValue(new Response(png, { status: 200 }));
    const url = await fetchGeneratedImageObjectUrl(
      "20240102/chat_11_ab12cd34.png",
    );
    expect(url).toBe("blob:mock-1");
    const [calledUrl, options] = vi.mocked(fetch).mock.calls[0];
    expect(String(calledUrl)).toBe(
      "/api/v1/uwuchat/images/20240102/chat_11_ab12cd34.png",
    );
    expect(options?.headers).toMatchObject({
      Authorization: "Bearer [REDACTED]",
    });
  });

  it("rejects on an HTTP error instead of yielding a URL", async () => {
    vi.mocked(fetch).mockResolvedValue(new Response("", { status: 401 }));
    await expect(
      fetchGeneratedImageObjectUrl("20240102/chat_11_ab12cd34.png"),
    ).rejects.toThrow("401");
  });

  it("rejects an unsafe id without fetching", async () => {
    await expect(
      fetchGeneratedImageObjectUrl("../../etc/passwd"),
    ).rejects.toThrow("Invalid generated image id");
    expect(fetch).not.toHaveBeenCalled();
  });
});
