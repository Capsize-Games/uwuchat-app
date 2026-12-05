import { useState } from "react";
import { useTranslation } from "react-i18next";
import styles from "./RecoveryKeyReveal.module.css";

interface RecoveryKeyRevealProps {
  recoveryKey: string;
  onDone: () => void;
}

export default function RecoveryKeyReveal({
  recoveryKey,
  onDone,
}: RecoveryKeyRevealProps) {
  const { t } = useTranslation();
  const [message, setMessage] = useState("");

  const copyKey = async () => {
    try {
      await navigator.clipboard.writeText(recoveryKey);
      setMessage(t("auth.recovery_key.copied"));
    } catch {
      setMessage(t("auth.recovery_key.copy_failed"));
    }
  };

  return (
    <section className={styles.panel} aria-labelledby="recovery-key-title">
      <h2 id="recovery-key-title" className={styles.title}>
        {t("auth.recovery_key.save_title")}
      </h2>
      <p>{t("auth.recovery_key.save_description")}</p>
      <pre className={styles.value} aria-label={t("auth.recovery_key.key_label")}>
        {recoveryKey}
      </pre>
      <div className={styles.actions}>
        <button type="button" className="btn btn-secondary" onClick={copyKey}>
          {t("auth.recovery_key.copy")}
        </button>
      </div>
      {message && <p className={styles.status} role="status">{message}</p>}
      <button type="button" className="btn btn-primary w-100" onClick={onDone}>
        {t("auth.recovery_key.saved_done")}
      </button>
    </section>
  );
}
