import { describe, expect, it } from "vitest";

import { normalizeKnownSubwordSplits } from "./subwordSplits";

describe("normalizeKnownSubwordSplits", () => {
  it("rejoins the known split compounds", () => {
    expect(normalizeKnownSubwordSplits("air unner")).toBe("airunner");
    expect(normalizeKnownSubwordSplits("re po")).toBe("repo");
    expect(normalizeKnownSubwordSplits("hugging face")).toBe("huggingface");
  });

  it("rejoins a compound inside a sentence", () => {
    expect(normalizeKnownSubwordSplits("the hugging face community")).toBe(
      "the huggingface community",
    );
  });

  it("leaves text without a known split alone", () => {
    expect(normalizeKnownSubwordSplits("GitHub CLI works")).toBe(
      "GitHub CLI works",
    );
  });

  it("does not merge words that are already correct", () => {
    // "repo" and "repository" are both intact here — nothing matches
    // the corrupted "re po" form, so nothing is touched.
    expect(normalizeKnownSubwordSplits("a repo is a repository")).toBe(
      "a repo is a repository",
    );
  });

  it("is idempotent", () => {
    const once = normalizeKnownSubwordSplits("air unner and re po");
    expect(normalizeKnownSubwordSplits(once)).toBe(once);
    expect(once).toBe("airunner and repo");
  });

  it("rejoins every occurrence, not just the first", () => {
    expect(normalizeKnownSubwordSplits("re po and re po")).toBe(
      "repo and repo",
    );
  });
});
