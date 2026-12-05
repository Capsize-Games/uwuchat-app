import { useCallback, useEffect, useState } from "react";
import { getCapsizeConfig, type CapsizeConfig } from "../api/capsize";
import {
  beginCapsizeAuthorization,
  type CapsizeFlow,
} from "../auth/capsizeOidc";

export interface CapsizeOAuthState {
  config: CapsizeConfig | null;
  loading: boolean;
  starting: boolean;
  error: string;
  start: (flow: CapsizeFlow, returnTo?: string) => Promise<void>;
  clearError: () => void;
}

export function useCapsizeOAuth(): CapsizeOAuthState {
  const [config, setConfig] = useState<CapsizeConfig | null>(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    getCapsizeConfig()
      .then((value) => { if (active) setConfig(value); })
      .catch(() => { if (active) setConfig(null); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const start = useCallback(async (flow: CapsizeFlow, returnTo = "/") => {
    setStarting(true);
    setError("");
    try {
      const resolved = config ?? await getCapsizeConfig();
      setConfig(resolved);
      await beginCapsizeAuthorization(resolved, flow, returnTo);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Capsize sign-in failed");
      setStarting(false);
    }
  }, [config]);

  const clearError = useCallback(() => setError(""), []);
  return { config, loading, starting, error, start, clearError };
}
