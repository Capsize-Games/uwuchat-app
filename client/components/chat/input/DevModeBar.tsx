import { useEffect, useState } from "react";
import Dropdown from "react-bootstrap/Dropdown";
import LucideIcon from "@/components/shared/LucideIcon";
import { useDevMode } from "../../../hooks/useDevMode";
import {
  listHeadlesscodeProjects,
  type HeadlesscodeProject,
} from "../../../api/headlesscode";
import {
  listDevHarnesses,
  startDevSession,
  type DevHarness,
} from "../../../api/devMode";
import styles from "./DevModeBar.module.css";

interface Props {
  conversationId: number | null;
  chatbotId: number | null;
}

function errorText(err: unknown, fallback: string): string {
  return err instanceof Error && err.message ? err.message : fallback;
}

/**
 * Dev-mode start bar: folder (project registry) + harness pickers
 * and a task box that launches a coding session directly, without
 * going through the chat agent's tool flow. Renders nothing
 * unless the user is a superuser on a Local Node (useDevMode);
 * the server enforces the same gate. Harnesses without a working
 * adapter are shown disabled and labelled, never hidden or faked.
 */
function presetKey(conversationId: number | null): string {
  return `devmode-preset-${conversationId ?? "none"}`;
}

function loadPreset(conversationId: number | null): { harness: string; model: string } {
  try {
    const raw = localStorage.getItem(presetKey(conversationId));
    if (!raw) return { harness: "headlesscode", model: "" };
    const parsed = JSON.parse(raw) as { harness?: string; model?: string };
    return { harness: parsed.harness ?? "headlesscode", model: parsed.model ?? "" };
  } catch {
    return { harness: "headlesscode", model: "" };
  }
}

export default function DevModeBar({ conversationId, chatbotId }: Props) {
  const devMode = useDevMode();
  const [projects, setProjects] = useState<HeadlesscodeProject[]>([]);
  const [projectId, setProjectId] = useState<number | null>(null);
  const [harnesses, setHarnesses] = useState<DevHarness[]>([]);
  const [harnessId, setHarnessId] = useState<string>(() => loadPreset(conversationId).harness);
  const [model, setModel] = useState<string>(() => loadPreset(conversationId).model);
  const [task, setTask] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    try {
      localStorage.setItem(presetKey(conversationId), JSON.stringify({ harness: harnessId, model }));
    } catch {
      /* Private mode keeps the preset in memory only. */
    }
  }, [conversationId, harnessId, model]);

  useEffect(() => {
    if (!devMode) return;
    let alive = true;
    listHeadlesscodeProjects()
      .then((res) => {
        if (!alive) return;
        setProjects(res.projects);
        setProjectId((prev) => prev ?? res.projects[0]?.id ?? null);
      })
      .catch(() => {
        if (alive) setError("Couldn't load registered projects.");
      });
    listDevHarnesses()
      .then((res) => {
        if (alive) setHarnesses(res.harnesses);
      })
      .catch(() => {
        if (alive) setError("Couldn't load the harness list.");
      });
    return () => {
      alive = false;
    };
  }, [devMode]);

  if (!devMode) return null;

  const project = projects.find((p) => p.id === projectId) ?? null;
  const harness = harnesses.find((h) => h.id === harnessId) ?? null;
  const canStart =
    !busy && project !== null && harness?.available === true &&
    task.trim().length > 0;

  async function handleStart(): Promise<void> {
    if (!canStart || project === null) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await startDevSession({
        project_id: project.id,
        harness: harnessId,
        task: task.trim(),
        model: model.trim() ? model.trim() : null,
        conversation_id: conversationId,
        chatbot_id: chatbotId,
      });
      setTask("");
      setNotice(`Session started on ${project.name}.`);
    } catch (err) {
      setError(errorText(err, "Couldn't start the session."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.bar} aria-label="Dev mode">
      <Dropdown className={styles.picker}>
        <Dropdown.Toggle
          as="button"
          className={styles.trigger}
          title="Pick the project folder for the dev session"
        >
          <LucideIcon name="folder-open" size={13} />
          <span>{project?.name ?? "No project"}</span>
        </Dropdown.Toggle>
        <Dropdown.Menu className={styles.menu}>
          {projects.length === 0 && (
            <Dropdown.Item className={styles.item} disabled>
              <span className={styles.itemLabel}>
                No registered projects
              </span>
              <span className={styles.itemDesc}>
                Register one in Settings first.
              </span>
            </Dropdown.Item>
          )}
          {projects.map((p) => (
            <Dropdown.Item
              key={p.id}
              className={styles.item}
              active={p.id === projectId}
              onClick={() => setProjectId(p.id)}
            >
              <span className={styles.itemLabel}>{p.name}</span>
              <span className={styles.itemDesc}>{p.repo_path}</span>
            </Dropdown.Item>
          ))}
        </Dropdown.Menu>
      </Dropdown>

      <Dropdown className={styles.picker}>
        <Dropdown.Toggle
          as="button"
          className={styles.trigger}
          title="Pick the coding harness for the dev session"
        >
          <LucideIcon name="wrench" size={13} />
          <span>{harness?.label ?? harnessId}</span>
        </Dropdown.Toggle>
        <Dropdown.Menu className={styles.menu}>
          {harnesses.map((h) => (
            <Dropdown.Item
              key={h.id}
              className={styles.item}
              active={h.id === harnessId}
              disabled={!h.available}
              onClick={() => setHarnessId(h.id)}
            >
              <span className={styles.itemLabel}>{h.label}</span>
              <span className={styles.itemDesc}>
                {h.available
                  ? h.supports_pause
                    ? "Start, pause, resume, and stop."
                    : "Start and stop (no pause)."
                  : "Not available yet — needs the host-agent follow-up."}
              </span>
            </Dropdown.Item>
          ))}
        </Dropdown.Menu>
      </Dropdown>

      <input
        className={styles.taskInput}
        value={model}
        onChange={(e) => setModel(e.target.value)}
        placeholder="Model preset (optional)…"
        aria-label="Model preset"
        disabled={busy}
      />
      <input
        className={styles.taskInput}
        value={task}
        onChange={(e) => setTask(e.target.value)}
        placeholder="Dev task for the coding agent…"
        aria-label="Dev task for the coding agent"
        disabled={busy}
      />
      <button
        type="button"
        className={styles.startBtn}
        disabled={!canStart}
        onClick={() => void handleStart()}
      >
        {busy ? "Starting…" : "Start"}
      </button>
      {notice && <span className={styles.notice}>{notice}</span>}
      {error && <span className={styles.error}>{error}</span>}
    </div>
  );
}
