import { useCallback, useState } from "react";
import { createRecoveryKey, RecoveryKeyRequestError, revokeRecoveryKey, rotateRecoveryKey, type RecoveryKeyStatus } from "../api/recoveryKey";

type Action = "create" | "rotate" | "revoke";
type SetStatus = (status: RecoveryKeyStatus | null) => void;

function errorCode(error: unknown, action: Action): string {
  if (error instanceof RecoveryKeyRequestError && error.status === 400) return "wrong-password";
  if (error instanceof RecoveryKeyRequestError && error.status === 409) return "state-conflict";
  return `${action}-failed`;
}

export function useRecoveryKeyActions(setStatus: SetStatus) {
  const [keyOnce, setKeyOnce] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const runAction = useCallback(async (action: Action, password: string) => {
    setError(""); setNotice(""); setBusy(true);
    try {
      await applyAction(action, password, setStatus, setKeyOnce, setNotice);
    } catch (caught) { setError(errorCode(caught, action)); }
    finally { setBusy(false); }
  }, [setStatus]);
  return { keyOnce, busy, error, notice, setError, runAction, clearKey: () => setKeyOnce(null) };
}

async function applyAction(action: Action, password: string, setStatus: SetStatus, setKey: (key: string | null) => void, setNotice: (value: string) => void) {
  if (action === "revoke") {
    await revokeRecoveryKey(password); setKey(null); setStatus({ enabled: false, created_at: null }); setNotice("revoked"); return;
  }
  const result = action === "create" ? await createRecoveryKey(password) : await rotateRecoveryKey(password);
  setKey(result.recovery_key); setStatus({ enabled: true, created_at: result.created_at });
}
