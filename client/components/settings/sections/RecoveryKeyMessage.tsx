import { useTranslation } from "react-i18next";
import styles from "./RecoveryKeyPanel.module.css";

interface RecoveryKeyMessageProps {
  error: string;
  notice: string;
}

export default function RecoveryKeyMessage({
  error,
  notice,
}: RecoveryKeyMessageProps) {
  const { t } = useTranslation();
  const message = error
    ? t(`settings.account.recovery_key.errors.${error}`)
    : notice
      ? t(`settings.account.recovery_key.${notice}`)
      : "";
  return message
    ? <p className={styles.message} role={error ? "alert" : "status"}>{message}</p>
    : null;
}
