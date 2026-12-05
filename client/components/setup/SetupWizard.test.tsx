// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import type { UserProfile } from "../../api/user";
import { SetupWizard } from "./SetupWizard";

const node = vi.hoisted(() => ({ value: true as boolean | null }));

vi.mock("../../hooks/useLocalNode", () => ({
  useLocalNode: () => node.value,
}));

vi.mock("./VerifyEmailStep", () => ({
  VerifyEmailStep: () => <div>email check step</div>,
}));

vi.mock("react-i18next", () => {
  const words: Record<string, string> = {
    "setup.step_titles.name": "What's your name?",
    "setup.step_titles.language": "Choose your language",
    "setup.step_titles.verify_email": "Verify Email",
    "setup.language.continue": "Continue",
    "setup.language.description": "Pick a language",
  };
  return {
    useTranslation: () => ({
      t: (key: string, opt?: unknown) =>
        typeof opt === "string" ? opt : (words[key] ?? key),
    }),
  };
});

const ERROR_WORDS =
  "Something went wrong finishing setup. Please try again.";

const savedUser: UserProfile = {
  id: 1,
  username: null,
  display_name: "Sam",
  gender: null,
  latitude: null,
  longitude: null,
  location_display_name: null,
  unit_system: null,
  preferred_language: "en",
  setup_complete: false,
  data: null,
  avatar_image: null,
  banner_image: null,
};

beforeEach(() => {
  node.value = true;
});

afterEach(() => {
  cleanup();
});

describe("SetupWizard saved local user", () => {
  it("shows words and Retry when finishing setup fails", async () => {
    const onSave = vi.fn(async () => true);
    const onComplete = vi.fn(async () => {
      throw new Error("down");
    });
    render(
      <SetupWizard
        user={savedUser}
        onSave={onSave}
        onComplete={onComplete}
      />,
    );
    // Saved name and language land on the language step with
    // words on screen, not a logo-only card.
    expect(screen.getByText("Choose your language")).toBeTruthy();
    expect(screen.queryByText("email check step")).toBeNull();
    fireEvent.click(screen.getByText("Continue"));
    expect(await screen.findByText(ERROR_WORDS)).toBeTruthy();
    fireEvent.click(screen.getByText("Retry"));
    await waitFor(() => {
      expect(onComplete).toHaveBeenCalledTimes(2);
    });
    expect(await screen.findByText(ERROR_WORDS)).toBeTruthy();
    expect(screen.getByText("Retry")).toBeTruthy();
  });

  it("keeps the email check step when not local", () => {
    node.value = false;
    render(
      <SetupWizard
        user={savedUser}
        onSave={async () => true}
        onComplete={async () => {}}
      />,
    );
    expect(screen.getByText("email check step")).toBeTruthy();
  });

  it("shows a loading word while the check runs", () => {
    node.value = null;
    render(
      <SetupWizard
        user={savedUser}
        onSave={async () => true}
        onComplete={async () => {}}
      />,
    );
    expect(screen.getByText("Loading...")).toBeTruthy();
    expect(screen.queryByText("Choose your language")).toBeNull();
  });
});
