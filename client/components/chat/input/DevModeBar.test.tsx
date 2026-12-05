import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

const mocks = vi.hoisted(() => ({
  devMode: { value: false },
  listProjects: vi.fn(),
  listHarnesses: vi.fn(),
  start: vi.fn(),
}));

vi.mock("../../../hooks/useDevMode", () => ({
  useDevMode: () => mocks.devMode.value,
}));

vi.mock("../../../api/headlesscode", () => ({
  listHeadlesscodeProjects: mocks.listProjects,
}));

vi.mock("../../../api/devMode", () => ({
  listDevHarnesses: mocks.listHarnesses,
  startDevSession: mocks.start,
}));
vi.mock("@/components/shared/LucideIcon", () => ({
  default: () => null,
}));

import DevModeBar from "./DevModeBar";

const PROJECTS = {
  projects: [
    {
      id: 7,
      name: "acme-web",
      repo_path: "/srv/acme",
      workspace_root: "/srv/work/acme",
    },
  ],
};

const HARNESSES = {
  harnesses: [
    {
      id: "headlesscode",
      label: "Headlesscode",
      available: true,
      supports_pause: true,
    },
    {
      id: "muse",
      label: "Muse",
      available: false,
      supports_pause: false,
    },
    {
      id: "codex",
      label: "Codex",
      available: false,
      supports_pause: false,
    },
  ],
};

describe("DevModeBar", () => {
  beforeEach(() => {
    mocks.devMode.value = false;
    mocks.listProjects.mockReset();
    mocks.listHarnesses.mockReset();
    mocks.start.mockReset();
    mocks.listProjects.mockResolvedValue(PROJECTS);
    mocks.listHarnesses.mockResolvedValue(HARNESSES);
    mocks.start.mockResolvedValue({
      headlesscode_session_id: "hc-9",
      project_id: 7,
      status: "running",
    });
  });

  it("renders nothing outside dev mode (hosted / non-superuser)", () => {
    const { container } = render(
      <DevModeBar conversationId={3} chatbotId={2} />,
    );
    expect(container.firstChild).toBeNull();
    expect(mocks.listProjects).not.toHaveBeenCalled();
  });

  it("shows folder + harness pickers and starts a session", async () => {
    mocks.devMode.value = true;
    const user = userEvent.setup();
    render(<DevModeBar conversationId={3} chatbotId={2} />);

    expect(await screen.findByText("acme-web")).toBeTruthy();
    expect(await screen.findByText("Headlesscode")).toBeTruthy();

    const input = screen.getByLabelText("Dev task for the coding agent");
    await user.type(input, "fix the login bug");
    await user.click(screen.getByRole("button", { name: "Start" }));

    expect(mocks.start).toHaveBeenCalledWith({
      project_id: 7,
      harness: "headlesscode",
      task: "fix the login bug",
      conversation_id: 3,
      chatbot_id: 2,
      model: null,
    });
    expect(
      await screen.findByText("Session started on acme-web."),
    ).toBeTruthy();
  });

  it("labels unavailable harnesses as not available yet", async () => {
    mocks.devMode.value = true;
    const user = userEvent.setup();
    render(<DevModeBar conversationId={null} chatbotId={null} />);

    await screen.findByText("Headlesscode");
    await user.click(screen.getByText("Headlesscode"));
    expect(
      await screen.findAllByText(/Not available yet/),
    ).toHaveLength(2);
  });
});
