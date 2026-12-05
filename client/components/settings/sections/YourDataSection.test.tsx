// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";

import "../../../i18n";
import YourDataSection from "./YourDataSection";

const UNUSED = {
  backUp: (): void => undefined,
  restore: (): void => undefined,
};

describe("YourDataSection words", () => {
  it("says backups are unavailable in plain words", () => {
    render(
      <YourDataSection
        info={null}
        status="unavailable"
        {...UNUSED}
      />,
    );
    expect(
      screen.getByText(
        "Backups are not available right now. They work " +
          "when UwUChat is running on this computer, so " +
          "the buttons above cannot be used here.",
      ),
    ).toBeTruthy();
    expect(
      screen.queryByText("settings.your_data.status.unavailable"),
    ).toBeNull();
    const backUp = screen.getByText(
      "Back up my data",
    ) as HTMLButtonElement;
    expect(backUp.disabled).toBe(true);
  });

  it("blames no picked file when saving a backup fails", () => {
    render(
      <YourDataSection
        info={{ data_dir: "/home/person/data", log_path: null }}
        status="backup-failed"
        {...UNUSED}
      />,
    );
    expect(
      screen.getByText(
        "Your backup could not be saved. Please try again.",
      ),
    ).toBeTruthy();
    expect(screen.queryByText(/you picked/)).toBeNull();
  });

  it("names the picked file only when a restore fails", () => {
    render(
      <YourDataSection
        info={{ data_dir: "/home/person/data", log_path: null }}
        status="restore-failed"
        {...UNUSED}
      />,
    );
    expect(
      screen.getByText(
        "That backup could not be put back. Check that " +
          "you picked a backup file made by UwUChat, " +
          "then try again.",
      ),
    ).toBeTruthy();
  });
});
