import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useTranslation } from "react-i18next";
import {
  getCapsizeIdentityStatus,
  unlinkCapsizeIdentity,
  type CapsizeIdentityStatus,
} from "../api/capsize";
import { useAuth } from "./useAuth";

export interface CapsizeIdentitySettingsState {
  status: CapsizeIdentityStatus | null;
  loading: boolean;
  unlinking: boolean;
  setUnlinking: (value: boolean) => void;
  password: string;
  setPassword: (value: string) => void;
  busy: boolean;
  error: string;
  notice: string;
  submitUnlink: (event: FormEvent) => Promise<void>;
}

type Translate = (key: string) => string;

export function useCapsizeIdentitySettings(): CapsizeIdentitySettingsState {
  const { t } = useTranslation();
  const { accessToken } = useAuth();
  const [status, setStatus] = useState<CapsizeIdentityStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [unlinking, setUnlinking] = useState(false);
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const reload = useCallback(
    () => reloadIdentityStatus(accessToken, t, setStatus, setError, setLoading),
    [accessToken, t],
  );
  useEffect(() => { void reload(); }, [reload]);
  const submitUnlink = useCallback(
    (event: FormEvent) => submitIdentityUnlink(
      event, accessToken, password, reload, t, setError, setNotice,
      setPassword, setUnlinking, setBusy,
    ),
    [accessToken, password, reload, t],
  );
  return {
    status, loading, unlinking, setUnlinking, password, setPassword,
    busy, error, notice, submitUnlink,
  };
}

async function reloadIdentityStatus(
  accessToken: string | null, t: Translate,
  setStatus: (value: CapsizeIdentityStatus) => void,
  setError: (value: string) => void,
  setLoading: (value: boolean) => void,
): Promise<void> {
  if (!accessToken) return;
  setLoading(true);
  try {
    setStatus(await getCapsizeIdentityStatus(accessToken));
    setError("");
  } catch (cause) {
    setError(cause instanceof Error ? cause.message : t("settings.account.capsize.status_failed"));
  } finally {
    setLoading(false);
  }
}

async function submitIdentityUnlink(
  event: FormEvent, accessToken: string | null, password: string,
  reload: () => Promise<void>, t: Translate, setError: (value: string) => void,
  setNotice: (value: string) => void, setPassword: (value: string) => void,
  setUnlinking: (value: boolean) => void, setBusy: (value: boolean) => void,
): Promise<void> {
  event.preventDefault();
  if (!accessToken) return;
  setBusy(true);
  setError("");
  setNotice("");
  try {
    await unlinkCapsizeIdentity(password, accessToken);
    setPassword("");
    setUnlinking(false);
    setNotice(t("settings.account.capsize.unlinked"));
    await reload();
  } catch (cause) {
    setError(cause instanceof Error ? cause.message : t("settings.account.capsize.action_failed"));
  } finally {
    setBusy(false);
  }
}
