// @vitest-environment jsdom
import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { LanguageStep } from "./LanguageStep";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, fallback?: string) => fallback ?? key,
  }),
}));

describe("LanguageStep skip", () => {
  it("shows no Skip button without onSkip", () => {
    render(
      <LanguageStep
        value="en"
        onChange={() => {}}
        onNext={() => {}}
      />,
    );
    expect(screen.queryByText("Skip")).toBeNull();
  });

  it("shows Skip and calls it when given", () => {
    const onSkip = vi.fn();
    render(
      <LanguageStep
        value="en"
        onChange={() => {}}
        onNext={() => {}}
        onSkip={onSkip}
      />,
    );
    fireEvent.click(screen.getByText("Skip"));
    expect(onSkip).toHaveBeenCalledTimes(1);
  });
});
