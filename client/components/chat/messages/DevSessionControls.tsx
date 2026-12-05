import { useCallback, useEffect, useState } from "react";
import { useDevMode } from "../../../hooks/useDevMode";
import type { HeadlesscodeSession } from "../../../api/headlesscode";
import {
  controlDevSession,
  getDevSessionPipeline,
  sendDevSessionToPipeline,
  type DevSessionAction,
} from "../../../api/devMode";
import styles from "./DevSessionControls.module.css";

const POLL_MS = 5_000;
const TERMINAL_PIPELINE = new Set([
  "VERIFIED",
  "FAILED",
  "CANCELLED",
  "ESCALATED",
]);
const SENDABLE = new Set([
  "paused",
  "cancelled",
  "completed",
  "failed",
]);

interface Props {
  sessionId: string;
  status?: string;
  supportsPause?: boolean;
  conductorChangeId?: string | null;
  onSessionChange: (session: HeadlesscodeSession) => void;
}

function errorText(err: unknown, fallback: string): string {
  return err instanceof Error && err.message ? err.message : fallback;
}

/**
 * Pause/Resume/Stop + Send-to-pipeline controls for one session
 * card. Renders nothing outside dev mode (superuser + Local
 * Node), so hosted session cards are unchanged. Pause is
 * disabled when the session's harness cannot pause. Once sent,
 * the Conductor changeset state is polled until it settles.
 */
export default function DevSessionControls({
  sessionId,
  status,
  supportsPause = true,
  conductorChangeId,
  onSessionChange,
}: Props) {
  const devMode = useDevMode();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [changeId, setChangeId] = useState<string | null>(
    conductorChangeId ?? null,
  );
  const [pipelineState, setPipelineState] = useState<string | null>(null);

  useEffect(() => {
    if (conductorChangeId) setChangeId(conductorChangeId);
  }, [conductorChangeId]);

  useEffect(() => {
    if (!devMode || !changeId) return;
    let alive = true;
    let timer: number | null = null;
    const poll = async (): Promise<void> => {
      try {
        const res = await getDevSessionPipeline(sessionId);
        if (!alive) return;
        const state = res.changeset?.state ?? null;
        setPipelineState(state);
        if (state !== null && TERMINAL_PIPELINE.has(state)) return;
      } catch {
        if (!alive) return;
      }
      timer = window.setTimeout(() => void poll(), POLL_MS);
    };
    void poll();
    return () => {
      alive = false;
      if (timer !== null) window.clearTimeout(timer);
    };
  }, [devMode, changeId, sessionId]);

  const runControl = useCallback(
    async (action: DevSessionAction) => {
      setBusy(action);
      setError(null);
      try {
        onSessionChange(await controlDevSession(sessionId, action));
      } catch (err) {
        setError(errorText(err, `Couldn't ${action} the session.`));
      } finally {
        setBusy(null);
      }
    },
    [sessionId, onSessionChange],
  );

  const runSend = useCallback(async () => {
    setBusy("send");
    setError(null);
    try {
      const res = await sendDevSessionToPipeline(sessionId);
      onSessionChange(res.session);
      setChangeId(
        res.session.conductor_change_id ?? res.changeset.change_id ?? null,
      );
      setPipelineState(res.changeset.state ?? null);
    } catch (err) {
      setError(errorText(err, "Couldn't send to the pipeline."));
    } finally {
      setBusy(null);
    }
  }, [sessionId, onSessionChange]);

  if (!devMode) return null;

  const isPaused = status === "paused";
  const isTerminal = SENDABLE.has(status ?? "") && status !== "paused";
  const canSend = !changeId && SENDABLE.has(status ?? "");

  return (
    <div className={styles.controls}>
      {!isTerminal && !isPaused && (
        <button
          type="button"
          className={styles.btn}
          disabled={busy !== null || !supportsPause}
          title={
            supportsPause
              ? "Pause the session between iterations"
              : "This harness cannot pause sessions"
          }
          onClick={() => void runControl("pause")}
        >
          Pause
        </button>
      )}
      {isPaused && (
        <button
          type="button"
          className={styles.btn}
          disabled={busy !== null}
          onClick={() => void runControl("resume")}
        >
          Resume
        </button>
      )}
      {!isTerminal && (
        <button
          type="button"
          className={styles.btn}
          disabled={busy !== null}
          onClick={() => void runControl("stop")}
        >
          Stop
        </button>
      )}
      {!changeId && (
        <button
          type="button"
          className={styles.btnPrimary}
          disabled={busy !== null || !canSend}
          title={
            canSend
              ? "Freeze the worktree into a Conductor changeset"
              : "Pause, stop, or finish the session first"
          }
          onClick={() => void runSend()}
        >
          Send to pipeline
        </button>
      )}
      {changeId && (
        <span className={styles.pipeline}>
          Pipeline {changeId}
          {pipelineState ? `: ${pipelineState}` : "…"}
        </span>
      )}
      {error && <span className={styles.error}>{error}</span>}
    </div>
  );
}
