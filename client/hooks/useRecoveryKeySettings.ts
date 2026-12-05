import { useEffect, useState } from "react";
import { getRecoveryKeyStatus, type RecoveryKeyStatus } from "../api/recoveryKey";
import { useRecoveryKeyActions } from "./useRecoveryKeyActions";

export interface RecoveryKeyControls {
  status: RecoveryKeyStatus | null;
  loading: boolean;
  keyOnce: string | null;
  busy: boolean;
  error: string;
  notice: string;
  runAction: ReturnType<typeof useRecoveryKeyActions>["runAction"];
  clearKey: () => void;
}

export function useRecoveryKeySettings(): RecoveryKeyControls {
  const [status, setStatus] = useState<RecoveryKeyStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const actions = useRecoveryKeyActions(setStatus);
  useEffect(() => {
    getRecoveryKeyStatus().then(setStatus).catch(() => actions.setError("status-failed"))
      .finally(() => setLoading(false));
  }, [actions.setError]);
  return { status, loading, ...actions };
}
