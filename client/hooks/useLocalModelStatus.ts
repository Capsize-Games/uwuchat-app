import { useEffect, useState } from "react";
import { getModelSetup } from "../api/modelSetup";

export type LocalModelStatus =
  | "unknown"
  | "ready"
  | "needs-setup";

/** Local app with no model chosen yet -> "needs-setup".
 *  Everything else (model chosen, or not the local app at
 *  all) -> "ready", so chat looks the same as before. */
export function useLocalModelStatus(): LocalModelStatus {
  const [status, setStatus] = useState<LocalModelStatus>("unknown");
  useEffect(() => {
    let gone = false;
    getModelSetup()
      .then((s) => {
        if (!gone) setStatus(s.configured ? "ready" : "needs-setup");
      })
      .catch(() => { if (!gone) setStatus("ready"); });
    return () => { gone = true; };
  }, []);
  return status;
}
