import { useCallback, useEffect, useRef, useState } from "react";
import type { Dispatch, FormEvent, SetStateAction } from "react";
import { useNavigate, type NavigateFunction } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  CapsizeApiError,
  linkCapsizeIdentity,
  loginWithCapsize,
  unlockCapsizeLogin,
} from "../api/capsize";
import { completeCapsizeAuthorization } from "../auth/capsizeOidc";
import type { CapsizeConfig } from "../api/capsize";
import { useAuth } from "./useAuth";
import { useCapsizeOAuth } from "./useCapsizeOAuth";

export type CallbackPhase =
  | "loading" | "link-password" | "unlock-password" | "unlinked" | "error";

export interface CapsizeCallbackState {
  phase: CallbackPhase;
  flow: "link" | "login";
  password: string;
  setPassword: (value: string) => void;
  busy: boolean;
  error: string;
  returnTo: string;
  navigate: (path: string) => void;
  submit: (event: FormEvent) => Promise<void>;
}

interface CallbackAuth {
  accessToken: string | null;
  isAuthenticated: boolean;
  isCheckingAuth: boolean;
  acceptTokens: (access: string, refresh: string) => Promise<void>;
}

type Translate = (key: string) => string;
type SetCallbackState = Dispatch<SetStateAction<CallbackStateData>>;

export function useCapsizeCallback(): CapsizeCallbackState {
  const navigate = useNavigate();
  const { t } = useTranslation();
  const auth = useAuth();
  const { config, loading } = useCapsizeOAuth();
  const [state, setState] = useState<CallbackStateData>(initialState);
  const started = useRef(false);
  useEffect(() => {
    if (started.current || auth.isCheckingAuth || loading) return;
    started.current = true;
    if (!config?.enabled) {
      setState((value) => ({ ...value, phase: "error", error: t("auth.capsize.unavailable") }));
      return;
    }
    void finishAuthorization(config, auth, t, setState);
  }, [auth, config, loading, t]);
  const submit = useCallback(
    (event: FormEvent) => submitAuthorization(event, state, auth, navigate, setState, t),
    [auth, navigate, state, t],
  );
  const setPassword = useCallback(
    (password: string) => setState((value) => ({ ...value, password })),
    [],
  );
  return { ...state, setPassword, navigate, submit };
}

interface CallbackStateData {
  phase: CallbackPhase;
  flow: "link" | "login";
  password: string;
  busy: boolean;
  error: string;
  externalAccessToken: string;
  lockedPair: Awaited<ReturnType<typeof loginWithCapsize>> | null;
  returnTo: string;
}

function initialState(): CallbackStateData {
  return {
    phase: "loading", flow: "login", password: "", busy: false,
    error: "", externalAccessToken: "", lockedPair: null, returnTo: "/",
  };
}

async function finishAuthorization(
  config: CapsizeConfig, auth: CallbackAuth, t: Translate,
  setState: SetCallbackState,
): Promise<void> {
  try {
    const result = await completeCapsizeAuthorization(config, window.location.search);
    if (result.flow === "link" && (!auth.isAuthenticated || !auth.accessToken)) {
      setState((value) => ({ ...value, phase: "error", error: t("auth.capsize.link_requires_signin") }));
      return;
    }
    const lockedPair = result.flow === "login"
      ? await loginWithCapsize(result.accessToken) : null;
    setState((value) => ({
      ...value,
      flow: result.flow,
      returnTo: result.returnTo,
      externalAccessToken: result.accessToken,
      lockedPair,
      phase: result.flow === "link" ? "link-password" : "unlock-password",
    }));
  } catch (cause) {
    setAuthorizationError(cause, setState);
  }
}

function setAuthorizationError(cause: unknown, setState: SetCallbackState): void {
  if (cause instanceof CapsizeApiError && cause.status === 401) {
    setState((value) => ({ ...value, phase: "unlinked" }));
    return;
  }
  const error = cause instanceof Error ? cause.message : "Capsize sign-in failed";
  setState((value) => ({ ...value, phase: "error", error }));
}

async function submitAuthorization(
  event: FormEvent,
  state: CallbackStateData,
  auth: CallbackAuth,
  navigate: NavigateFunction,
  setState: SetCallbackState,
  t: Translate,
): Promise<void> {
  event.preventDefault();
  setState((value) => ({ ...value, busy: true, error: "" }));
  try {
    await submitCredentials(state, auth, navigate, t);
  } catch (cause) {
    const error = cause instanceof Error ? cause.message : t("auth.capsize.action_failed");
    setState((value) => ({ ...value, error }));
  } finally {
    setState((value) => ({ ...value, busy: false }));
  }
}

async function submitCredentials(
  state: CallbackStateData, auth: CallbackAuth,
  navigate: NavigateFunction, t: Translate,
): Promise<void> {
  if (state.flow === "link" && auth.accessToken) {
    await linkCapsizeIdentity(state.externalAccessToken, state.password, auth.accessToken);
    window.dispatchEvent(new CustomEvent("airunner:open-settings-section", { detail: { section: "account" } }));
    navigate(state.returnTo);
    return;
  }
  if (!state.lockedPair) throw new Error(t("auth.capsize.login_failed"));
  const pair = await unlockCapsizeLogin(state.lockedPair.access_token, state.password);
  await auth.acceptTokens(pair.access_token, pair.refresh_token);
  navigate(state.returnTo);
}
