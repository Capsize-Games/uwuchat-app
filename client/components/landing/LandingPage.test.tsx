// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { createInstance } from "i18next";
import { I18nextProvider, initReactI18next } from "react-i18next";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it } from "vitest";
import en from "../../i18n/en.json";
import LandingPage from "./LandingPage";

async function renderLanding(): Promise<void> {
  const instance = createInstance();
  await instance.use(initReactI18next).init({
    lng: "en",
    fallbackLng: "en",
    resources: { en: { translation: en } },
    interpolation: { escapeValue: false },
  });
  render(
    <I18nextProvider i18n={instance}>
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>
    </I18nextProvider>,
  );
}

describe("LandingPage (splash redesign)", () => {
  afterEach(() => {
    cleanup();
  });

  it("names the product and states where it runs", async () => {
    await renderLanding();
    expect(
      screen.getByRole("heading", { level: 1, name: "UwUChat" }),
    ).toBeDefined();
    expect(screen.getByText("What it is")).toBeDefined();
    expect(screen.getByText("What it is not")).toBeDefined();
    expect(screen.getByText("How it runs")).toBeDefined();
    expect(screen.getByText("Your data")).toBeDefined();
    expect(screen.getByText("Limits")).toBeDefined();
  });

  it("has no register funnel, pricing, or screenshot", async () => {
    await renderLanding();
    expect(screen.queryByText(/pricing/i)).toBeNull();
    expect(screen.queryByText(/messages \/ month/i)).toBeNull();
    expect(screen.queryByText(/remembers you/i)).toBeNull();
    expect(document.querySelector("img")).toBeNull();
    const hrefs = Array.from(document.querySelectorAll("a")).map(
      (a) => a.getAttribute("href") ?? "",
    );
    expect(hrefs.some((h) => h.includes("/register"))).toBe(false);
  });

  it("download links the published Linux build", async () => {
    await renderLanding();
    const links = screen.getAllByRole("link", { name: "Download" });
    const link = links.find(
      (el) => el.getAttribute("aria-describedby") === "dl-status",
    );
    expect(link).toBeDefined();
    expect(link?.getAttribute("href")).toContain(
      "releases/download/local-node-v0.1.0/" +
        "UwUChat-LocalNode-0.1.0-x86_64.AppImage",
    );
    expect(
      screen.getByText(
        "Linux build 0.1.0 is available for download. " +
          "Windows and macOS builds are not published yet.",
      ),
    ).toBeDefined();
    expect(
      screen.getByText(
        "The Linux build is published on GitHub Releases. " +
          "Windows and macOS builds are not published yet.",
      ),
    ).toBeDefined();
    expect(screen.queryByText(/not published yet.*source/i)).toBeNull();
    expect(screen.queryByText(/telemetry/i)).toBeNull();
    expect(screen.queryByText(/keyring/i)).toBeNull();
  });

  it("states Apache-2.0 and the owner ETH address", async () => {
    await renderLanding();
    expect(
      screen.getByText("UwUChat is licensed under Apache-2.0."),
    ).toBeDefined();
    expect(screen.queryByText(/license is not final/i)).toBeNull();
    expect(document.body.textContent).toContain(
      "0x4897273460cbE91Fc0a843c53AAf7737b5f5Fa29",
    );
    expect(document.body.textContent).not.toContain(
      "0x02030569e866e22C9991f55Db0445eeAd2d646c8",
    );
  });
});
