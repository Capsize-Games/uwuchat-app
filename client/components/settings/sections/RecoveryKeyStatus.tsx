import { useTranslation } from "react-i18next";
import type { RecoveryKeyStatus as RecoveryKeyState } from "../../../api/recoveryKey";
import styles from "./RecoveryKeyPanel.module.css";

interface RecoveryKeyStatusProps {
  status: RecoveryKeyState | null;
  loading: boolean;
}

export default function RecoveryKeyStatus({
  status,
  loading,
}: RecoveryKeyStatusProps) {
  const { t } = useTranslation();
  const text = loading
    ? t("settings.account.recovery_key.loading")
    : status?.enabled
      ? t("settings.account.recovery_key.enabled", {
          date: status.created_at
            ? new Date(status.created_at).toLocaleDateString()
            : "",
        })
      : t("settings.account.recovery_key.disabled");
  return <p className={styles.status} aria-live="polite">{text}</p>;
}
