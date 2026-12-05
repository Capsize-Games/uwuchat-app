import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

const mocks = vi.hoisted(() => ({
  devMode: { value: true },
  control: vi.fn(),
  send: vi.fn(),
  pipeline: vi.fn(),
}));

vi.mock("../../../hooks/useDevMode", () => ({
  useDevMode: () => mocks.devMode.value,
}));

vi.mock("../../../api/devMode", () => ({
  controlDevSession: mocks.control,
  sendDevSessionToPipeline: mocks.send,
  getDevSessionPipeline: mocks.pipeline,
}));

import DevSessionControls from "./DevSessionControls";

const SESSION_ID = "hc-sess-7";

function session(status: string, supportsPause = true) {
  return {
    headlesscode_session_id: SESSION_ID,
    project_id: 1,
    status,
    harness: "headlesscode",
    supports_pause: supportsPause,
    conductor_change_id: null,
  };
}

describe("DevSessionControls", () => {
  beforeEach(() => {
    mocks.devMode.value = true;
    mocks.control.mockReset();
    mocks.send.mockReset();
    mocks.pipeline.mockReset();
    mocks.pipeline.mockResolvedValue({
      sent: true,
      change_id: "uwu-abc",
      changeset: { change_id: "uwu-abc", state: "VERIFIED" },
    });
  });

  it("renders nothing outside dev mode", () => {
    mocks.devMode.value = false;
    const { container } = render(
      <DevSessionControls
        sessionId={SESSION_ID}
        status="running"
        onSessionChange={vi.fn()}
      />,
    );
    expect(container.firstChild).toBeNull();
  });

  it("pauses via the dev API and reports the new session state", async () => {
    const onChange = vi.fn();
    mocks.control.mockResolvedValue(session("paused"));
    const user = userEvent.setup();
    render(
      <DevSessionControls
        sessionId={SESSION_ID}
        status="running"
        onSessionChange={onChange}
      />,
    );
    await user.click(screen.getByRole("button", { name: "Pause" }));
    expect(mocks.control).toHaveBeenCalledWith(SESSION_ID, "pause");
    expect(onChange).toHaveBeenCalledWith(session("paused"));
  });

  it("disables Pause when the harness cannot pause", () => {
    render(
      <DevSessionControls
        sessionId={SESSION_ID}
        status="running"
        supportsPause={false}
        onSessionChange={vi.fn()}
      />,
    );
    const pause = screen.getByRole("button", {
      name: "Pause",
    }) as HTMLButtonElement;
    expect(pause.disabled).toBe(true);
  });

  it("keeps Send disabled while running, enables it once paused", () => {
    const { rerender } = render(
      <DevSessionControls
        sessionId={SESSION_ID}
        status="running"
        onSessionChange={vi.fn()}
      />,
    );
    const sendBtn = () =>
      screen.getByRole("button", {
        name: "Send to pipeline",
      }) as HTMLButtonElement;
    expect(sendBtn().disabled).toBe(true);
    rerender(
      <DevSessionControls
        sessionId={SESSION_ID}
        status="paused"
        onSessionChange={vi.fn()}
      />,
    );
    expect(sendBtn().disabled).toBe(false);
  });

  it("sends to the pipeline and shows the polled state", async () => {
    mocks.send.mockResolvedValue({
      session: {
        ...session("paused"),
        conductor_change_id: "uwu-abc",
      },
      changeset: { change_id: "uwu-abc", state: "QUEUED" },
    });
    const user = userEvent.setup();
    render(
      <DevSessionControls
        sessionId={SESSION_ID}
        status="paused"
        onSessionChange={vi.fn()}
      />,
    );
    await user.click(
      screen.getByRole("button", { name: "Send to pipeline" }),
    );
    expect(mocks.send).toHaveBeenCalledWith(SESSION_ID);
    expect(
      await screen.findByText(/Pipeline uwu-abc: VERIFIED/),
    ).toBeTruthy();
  });
});
