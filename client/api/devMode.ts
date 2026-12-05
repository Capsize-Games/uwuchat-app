import { request } from "@/api/client-base";
import type { HeadlesscodeSession } from "./headlesscode";

const BASE = "/api/v1/uwuchat/dev";

/** One harness registry entry (mirrors server harnesses/registry). */
export interface DevHarness {
  id: string;
  label: string;
  available: boolean;
  supports_pause: boolean;
}

export type StartDevSessionInput = {
  project_id: number;
  harness: string;
  task: string;
  mode?: string | null;
  model?: string | null;
  conversation_id?: number | null;
  chatbot_id?: number | null;
  board_card_id?: string | null;
};

/** The Conductor changeset a session became (free-form pipeline body). */
export type Changeset = Record<string, unknown> & {
  change_id?: string;
  state?: string;
  pr_url?: string | null;
};

export interface SendToPipelineResult {
  session: HeadlesscodeSession;
  changeset: Changeset;
}

export interface PipelineStatus {
  sent: boolean;
  change_id?: string | null;
  changeset?: Changeset | null;
}

export async function listDevHarnesses(): Promise<{
  harnesses: DevHarness[];
}> {
  return request<{ harnesses: DevHarness[] }>("GET", `${BASE}/harnesses`);
}

export async function startDevSession(
  body: StartDevSessionInput,
): Promise<HeadlesscodeSession> {
  return request<HeadlesscodeSession>("POST", `${BASE}/sessions`, body);
}

export type DevSessionAction = "pause" | "resume" | "stop";

export async function controlDevSession(
  sessionId: string,
  action: DevSessionAction,
): Promise<HeadlesscodeSession> {
  return request<HeadlesscodeSession>(
    "POST",
    `${BASE}/sessions/${encodeURIComponent(sessionId)}/${action}`,
    {},
  );
}

export async function sendDevSessionToPipeline(
  sessionId: string,
  boardCardId?: string | null,
): Promise<SendToPipelineResult> {
  return request<SendToPipelineResult>(
    "POST",
    `${BASE}/sessions/${encodeURIComponent(sessionId)}/send-to-pipeline`,
    boardCardId ? { board_card_id: boardCardId } : {},
  );
}

export async function getDevSessionPipeline(
  sessionId: string,
): Promise<PipelineStatus> {
  return request<PipelineStatus>(
    "GET",
    `${BASE}/sessions/${encodeURIComponent(sessionId)}/pipeline`,
  );
}
