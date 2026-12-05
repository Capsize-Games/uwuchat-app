import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchLocalNode, parseLocalNode } from "./localNode";

describe("parseLocalNode", () => {
  it("reads the local flag from the signup check", () => {
    expect(parseLocalNode({ local_node: true })).toBe(true);
    expect(parseLocalNode({ local_node: false })).toBe(false);
  });

  it("treats anything unclear as not local", () => {
    expect(parseLocalNode({ required: false })).toBe(false);
    expect(parseLocalNode({ local_node: "true" })).toBe(false);
    expect(parseLocalNode(null)).toBe(false);
    expect(parseLocalNode("local")).toBe(false);
    expect(parseLocalNode(undefined)).toBe(false);
  });
});

describe("fetchLocalNode", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("reads the flag from the check", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        json: async () => ({ local_node: true }),
      })),
    );
    await expect(fetchLocalNode()).resolves.toBe(true);
  });

  it("gives up to not local when the check hangs", async () => {
    vi.useFakeTimers();
    const hang = (
      _url: string,
      init?: { signal?: AbortSignal },
    ) =>
      new Promise((_done, reject) => {
        init?.signal?.addEventListener("abort", () => {
          reject(new Error("stopped"));
        });
      });
    vi.stubGlobal("fetch", vi.fn(hang));
    const answer = fetchLocalNode();
    await vi.advanceTimersByTimeAsync(5000);
    await expect(answer).resolves.toBe(false);
  });

  it("counts a failed check as not local", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new Error("down");
      }),
    );
    await expect(fetchLocalNode()).resolves.toBe(false);
  });
});
