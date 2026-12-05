// @vitest-environment jsdom
import { describe, expect, it, vi } from "vitest";

const { wsHost, wsTokenSuffix } = vi.hoisted(() => ({
  wsHost: vi.fn(() => "host.test:8188"),
  wsTokenSuffix: vi.fn(() => ""),
}));
vi.mock("@/api/client-base", () => ({
  request: vi.fn(),
  wsHost,
  wsTokenSuffix,
}));

import { ttsWsUrl } from "./chat";

describe("ttsWsUrl", () => {
  it("builds the TTS socket URL without a token when signed out", () => {
    wsTokenSuffix.mockReturnValue("");
    expect(ttsWsUrl()).toBe("ws://host.test:8188/api/v1/tts/ws");
  });

  it("appends the events-socket token suffix when signed in", () => {
    wsTokenSuffix.mockReturnValue("?token=test-jwt");
    expect(ttsWsUrl()).toBe(
      "ws://host.test:8188/api/v1/tts/ws?token=test-jwt",
    );
  });
});
