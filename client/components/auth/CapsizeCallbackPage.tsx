import { useTranslation } from "react-i18next";
import { useCapsizeCallback, type CapsizeCallbackState } from "../../hooks/useCapsizeCallback";
import { PublicShell } from "../layout/PublicShell";
import styles from "./AuthShared.module.css";

export default function CapsizeCallbackPage() {
  const { t } = useTranslation();
  const state = useCapsizeCallback();
  return (
    <PublicShell>
      <div className={`auth-page ${styles.page}`}>
        <section className={`auth-card ${styles.cardSm}`} aria-live="polite">
          {renderCallbackContent(state, t)}
        </section>
      </div>
    </PublicShell>
  );
}

function renderCallbackContent(state: CapsizeCallbackState, t: (key: string) => string) {
  if (state.phase === "loading") return <p role="status">{t("auth.capsize.processing")}</p>;
  if (state.phase === "unlinked") return renderUnlinked(state, t);
  if (state.phase === "error") return renderError(state, t);
  return renderPasswordStep(state, t);
}

function renderUnlinked(state: CapsizeCallbackState, t: (key: string) => string) {
  return (
    <>
      <h1 className={styles.title}>{t("auth.capsize.unlinked_title")}</h1>
      <p>{t("auth.capsize.unlinked_description")}</p>
      <button className="btn btn-primary w-100" onClick={() => state.navigate("/login?capsize=not_linked")}>
        {t("auth.capsize.existing_account")}
      </button>
    </>
  );
}

function renderError(state: CapsizeCallbackState, t: (key: string) => string) {
  return (
    <>
      <h1 className={styles.title}>{t("auth.capsize.error_title")}</h1>
      <p className="alert alert-danger" role="alert">
        {state.error || t("auth.capsize.login_failed")}
      </p>
      <button className="btn btn-primary w-100" onClick={() => state.navigate("/login")}>
        {t("auth.capsize.back_to_login")}
      </button>
    </>
  );
}

function renderPasswordStep(state: CapsizeCallbackState, t: (key: string) => string) {
  const link = state.flow === "link";
  return (
    <>
      <h1 className={styles.title}>
        {t(link ? "auth.capsize.link_title" : "auth.capsize.unlock_title")}
      </h1>
      <p>{t(link ? "auth.capsize.link_description" : "auth.capsize.unlock_description")}</p>
      <form onSubmit={state.submit}>
        <label className="form-label" htmlFor="capsize-uwu-password">
          {t("auth.capsize.password_label")}
        </label>
        <input
          id="capsize-uwu-password" className="form-control auth-input mb-3"
          type="password" autoComplete="current-password" value={state.password}
          onChange={(event) => state.setPassword(event.target.value)} required
        />
        {state.error && <p className="alert alert-danger py-2" role="alert">{state.error}</p>}
        <button className="btn btn-primary w-100" type="submit" disabled={state.busy || !state.password}>
          {state.busy ? t("auth.capsize.submitting") : t(link ? "auth.capsize.link_submit" : "auth.capsize.unlock_submit")}
        </button>
      </form>
    </>
  );
}
