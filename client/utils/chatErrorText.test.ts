import { describe, expect, it } from "vitest";
import { friendlyChatError } from "./chatErrorText";

describe("friendlyChatError", () => {
  it("turns the raw no-model error into plain words", () => {
    const text = friendlyChatError("LLM runtime unavailable");
    expect(text).toContain("No AI model is set up yet");
    expect(text).not.toContain("runtime");
  });

  it("says the model may still be loading on a timeout", () => {
    const text = friendlyChatError("Request timed out after 30s");
    expect(text).toContain("may still be loading");
    expect(text).toContain("try again");
  });

  it("leaves other errors as they are", () => {
    expect(friendlyChatError("Network is down")).toBe("Network is down");
  });
});
