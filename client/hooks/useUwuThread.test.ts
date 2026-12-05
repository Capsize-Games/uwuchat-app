import { describe, expect, it } from "vitest";
import { mapThreadMessage } from "./useUwuThread";

describe("mapThreadMessage", () => {
  it("carries generated image references through to the Message", () => {
    const msg = mapThreadMessage({
      role: "assistant",
      content: "**Generated image** (64x64): a fox",
      generated_image_id: "20240102/chat_11_ab12cd34.png",
      generated_image_prompt: "a fox",
    });
    expect(msg.generated_image_id).toBe("20240102/chat_11_ab12cd34.png");
    expect(msg.generated_image_prompt).toBe("a fox");
    expect(msg.content).toContain("Generated image");
  });

  it("leaves image fields undefined for ordinary messages", () => {
    const msg = mapThreadMessage({ role: "user", content: "hi" });
    expect(msg.generated_image_id).toBeUndefined();
    expect(msg.generated_image_prompt).toBeUndefined();
    expect(msg.role).toBe("user");
  });

  it("coerces non-string image fields and falls back to timestamp", () => {
    const msg = mapThreadMessage({
      role: "assistant",
      content: "x",
      timestamp: "2024-01-02T03:04:05Z",
      bot_mood: "happy",
    });
    expect(msg.created_at).toBe("2024-01-02T03:04:05Z");
    expect(msg.bot_mood).toBe("happy");
  });
});
