import type { HeadlesscodeSessionEvent } from "../../../api/headlesscode";

/** Map a headlesscode status onto a StatusPill icon/label pair. */
export function statusDisplay(status: string | undefined): {
  iconName: string;
  label: string;
} {
  switch (status) {
    case "running":
      return { iconName: "loader", label: "Running" };
    case "paused":
      return { iconName: "pause", label: "Paused" };
    case "completed":
      return { iconName: "circle-check", label: "Completed" };
    case "cancelled":
      return { iconName: "circle-stop", label: "Stopped" };
    case "failed":
      return { iconName: "circle-stop", label: "Failed" };
    default:
      return { iconName: "circle-dot", label: status || "Starting" };
  }
}

/** Short human label for one event row in the live feed. */
export function eventSummary(event: HeadlesscodeSessionEvent): string {
  const raw = event.raw_event ?? {};
  const kind = String(raw.chat_block_kind ?? raw.type ?? "").toUpperCase();
  const text = String(raw.content ?? raw.text ?? "");
  const head = text.length > 90 ? `${text.slice(0, 90)}…` : text;
  return head ? `${kind}: ${head}` : kind || "event";
}
