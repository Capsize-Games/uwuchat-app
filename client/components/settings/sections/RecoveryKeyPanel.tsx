import { useTranslation } from "react-i18next";
import RecoveryKeyReveal from "../../auth/RecoveryKeyReveal";
import { useRecoveryKeySettings } from "../../../hooks/useRecoveryKeySettings";
import RecoveryKeyCredentialForm from "./RecoveryKeyCredentialForm";
import RecoveryKeyMessage from "./RecoveryKeyMessage";
import RecoveryKeyStatus from "./RecoveryKeyStatus";
import styles from "./RecoveryKeyPanel.module.css";

export default function RecoveryKeyPanel() {
  const { t } = useTranslation();
  const recovery = useRecoveryKeySettings();
  if (recovery.keyOnce) return <RecoveryKeyReveal recoveryKey={recovery.keyOnce} onDone={recovery.clearKey} />;
  return (
    <section className={styles.panel} aria-labelledby="recovery-key-heading">
      <h6 id="recovery-key-heading">{t("settings.account.recovery_key.title")}</h6>
      <p>{t("settings.account.recovery_key.description")}</p>
      <p className={styles.note} role="note">{t("settings.account.recovery_key.storage_note")}</p>
      <RecoveryKeyStatus status={recovery.status} loading={recovery.loading} />
      <RecoveryKeyCredentialForm recovery={recovery} />
      <RecoveryKeyMessage error={recovery.error} notice={recovery.notice} />
    </section>
  );
}
