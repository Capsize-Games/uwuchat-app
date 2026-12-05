// @vitest-environment jsdom
import {
  describe, it, expect, vi, beforeEach, afterEach,
} from "vitest";
import {
  cleanup, render, screen, waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";

const mocks = vi.hoisted(() => ({
  get: vi.fn(),
  save: vi.fn(),
  check: vi.fn(),
}));

vi.mock("../../../api/modelSetup", () => ({
  getModelSetup: mocks.get,
  saveModelSetup: mocks.save,
  checkOllama: mocks.check,
}));

import ModelSettingsSection from "./ModelSettingsSection";

const EMPTY = {
  provider: "none", model: "", base_url: "", has_api_key: false,
  configured: false, env_managed: false,
};

describe("ModelSettingsSection", () => {
  afterEach(() => cleanup());
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.get.mockResolvedValue(EMPTY);
    mocks.check.mockResolvedValue({
      ok: true, code: "", models: ["llama3.2"],
    });
    mocks.save.mockResolvedValue({
      ...EMPTY, provider: "ollama", configured: true,
    });
  });

  it("shows the three plain choices", async () => {
    render(<ModelSettingsSection />);
    expect(await screen.findByText("On this computer (Ollama)"))
      .toBeTruthy();
    expect(screen.getByText("Online (OpenRouter)")).toBeTruthy();
    expect(screen.getByText("Not set up yet")).toBeTruthy();
  });

  it("lists found models and saves the Ollama choice", async () => {
    const user = userEvent.setup();
    render(<ModelSettingsSection />);
    await user.click(
      await screen.findByText("On this computer (Ollama)"),
    );
    expect(await screen.findByText("llama3.2")).toBeTruthy();
    await user.click(screen.getByText("Save"));
    await waitFor(() => expect(mocks.save).toHaveBeenCalled());
    const sent = mocks.save.mock.calls[0][0];
    expect(sent.provider).toBe("ollama");
    expect(await screen.findByText("Saved.")).toBeTruthy();
  });

  it("keeps the saved key when switching choice", async () => {
    const user = userEvent.setup();
    mocks.get.mockResolvedValue({
      ...EMPTY, provider: "openrouter", has_api_key: true,
      configured: true,
    });
    render(<ModelSettingsSection />);
    await user.click(
      await screen.findByText("On this computer (Ollama)"),
    );
    expect(await screen.findByText("llama3.2")).toBeTruthy();
    await user.click(screen.getByText("Save"));
    await waitFor(() => expect(mocks.save).toHaveBeenCalled());
    const sent = mocks.save.mock.calls[0][0];
    expect(sent.provider).toBe("ollama");
    expect("api_key" in sent).toBe(false);
  });

  it("does not save when Ollama cannot be reached", async () => {
    const user = userEvent.setup();
    mocks.check.mockResolvedValue({
      ok: false, code: "no_reply", models: [],
    });
    render(<ModelSettingsSection />);
    await user.click(
      await screen.findByText("On this computer (Ollama)"),
    );
    expect(
      await screen.findByText(/Ollama not found/),
    ).toBeTruthy();
    await user.click(screen.getByText("Save"));
    expect(await screen.findByText(
      /Could not reach Ollama at that address/,
    )).toBeTruthy();
    expect(mocks.save).not.toHaveBeenCalled();
    expect(screen.queryByText("Saved.")).toBeNull();
  });

  it("shows steps when Ollama has no models yet", async () => {
    const user = userEvent.setup();
    mocks.check.mockResolvedValue({
      ok: true, code: "", models: [],
    });
    render(<ModelSettingsSection />);
    await user.click(
      await screen.findByText("On this computer (Ollama)"),
    );
    expect(
      await screen.findByText("ollama pull llama3.2"),
    ).toBeTruthy();
    expect(screen.getByText("Copy")).toBeTruthy();
  });

  it("shows the server words when a save is refused", async () => {
    const user = userEvent.setup();
    mocks.save.mockRejectedValue(
      new Error("That address does not look right."),
    );
    render(<ModelSettingsSection />);
    await user.click(
      await screen.findByText("On this computer (Ollama)"),
    );
    expect(await screen.findByText("llama3.2")).toBeTruthy();
    await user.click(screen.getByText("Save"));
    expect(await screen.findByText(
      "That address does not look right.",
    )).toBeTruthy();
  });

  it("asks for a key before saving the online choice", async () => {
    const user = userEvent.setup();
    render(<ModelSettingsSection />);
    await user.click(await screen.findByText("Online (OpenRouter)"));
    await user.click(screen.getByText("Save"));
    expect(
      await screen.findByText(/Add your OpenRouter key/),
    ).toBeTruthy();
    expect(mocks.save).not.toHaveBeenCalled();
  });
});
