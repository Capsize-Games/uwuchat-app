import { useTranslation } from "react-i18next";
import type { CapsizeIdentityStatus } from "../../../api/capsize";
import { useCapsizeOAuth } from "../../../hooks/useCapsizeOAuth";
import {
  useCapsizeIdentitySettings,
  type CapsizeIdentitySettingsState,
} from "../../../hooks/useCapsizeIdentitySettings";
import type { CapsizeOAuthState } from "../../../hooks/useCapsizeOAuth";
import { SettingsButton } from "../SettingsButton";
import styles from "./RecoveryKeyPanel.module.css";

export default function CapsizeIdentityPanel() {
  const { t } = useTranslation();
  const oauth = useCapsizeOAuth();
  const state = useCapsizeIdentitySettings();
  const linkedStatus = state.status;
  return (
    <section className={styles.panel} aria-labelledby="capsize-identity-heading">
      <h6 id="capsize-identity-heading">{t("settings.account.capsize.title")}</h6>
      <p>{t("settings.account.capsize.description")}</p>
      <p className={styles.status} aria-live="polite">
        {renderIdentityStatus(state.status?.linked, state.loading, t)}
      </p>
      {linkedStatus && renderIdentityAction({ ...state, status: linkedStatus }, oauth, t)}
      {(state.error || oauth.error) && <p className="alert alert-danger py-2" role="alert">{state.error || oauth.error}</p>}
      {state.notice && <p className="alert alert-success py-2" role="status">{state.notice}</p>}
    </section>
  );
}

function renderIdentityStatus(linked: boolean | undefined, loading: boolean, t: (key: string) => string) {
  if (loading) return t("settings.account.capsize.loading");
  return t(linked ? "settings.account.capsize.linked" : "settings.account.capsize.not_linked");
}

function renderIdentityAction(
  state: CapsizeIdentitySettingsState & { status: CapsizeIdentityStatus },
  oauth: CapsizeOAuthState,
  t: (key: string) => string,
) {
  if (state.status.linked) return renderUnlinkControls(state, t);
  if (!oauth.loading && (!oauth.config || !oauth.config.enabled)) {
    return <p className={styles.status}>{t("settings.account.capsize.unavailable")}</p>;
  }
  return renderLinkButton(oauth, t);
}

function renderUnlinkControls(
  state: CapsizeIdentitySettingsState,
  t: (key: string) => string,
) {
  if (!state.unlinking) {
    return <SettingsButton type="button" onClick={() => state.setUnlinking(true)}>{t("settings.account.capsize.unlink")}</SettingsButton>;
  }
  return (
    <form onSubmit={state.submitUnlink}>
      <label className="form-label small" htmlFor="capsize-unlink-password">{t("settings.account.capsize.password_label")}</label>
      <input id="capsize-unlink-password" className="form-control auth-input mb-2" type="password" autoComplete="current-password" value={state.password} onChange={(event) => state.setPassword(event.target.value)} required />
      <div className={styles.actions}>
        <SettingsButton type="submit" variant="danger" disabled={state.busy}>{state.busy ? t("settings.account.capsize.submitting") : t("settings.account.capsize.confirm_unlink")}</SettingsButton>
        <SettingsButton type="button" onClick={() => state.setUnlinking(false)}>{t("settings.account.capsize.cancel")}</SettingsButton>
      </div>
    </form>
  );
}

function renderLinkButton(oauth: CapsizeOAuthState, t: (key: string) => string) {
  const disabled = oauth.loading || oauth.starting || oauth.config?.enabled === false;
  const label = oauth.starting ? "settings.account.capsize.connecting" : "settings.account.capsize.link";
  return (
    <SettingsButton type="button" disabled={disabled} onClick={() => void oauth.start("link", window.location.pathname + window.location.search + window.location.hash)}>
      {t(label)}
    </SettingsButton>
  );
}
