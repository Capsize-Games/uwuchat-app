import { useTranslation } from "react-i18next";
import styles from "./RecoveryKeyPanel.module.css";

interface RecoveryKeyActionsProps {
  enabled: boolean;
  busy: boolean;
  password: string;
  action: "create" | "rotate";
  onRevoke: () => void;
}

export default function RecoveryKeyActions({
  enabled,
  busy,
  password,
  action,
  onRevoke,
}: RecoveryKeyActionsProps) {
  const { t } = useTranslation();
  return (
    <div className={styles.actions}>
      <button
        type="submit"
        className="btn btn-primary"
        disabled={busy || !password}
      >
        {t(`settings.account.recovery_key.${action}`)}
      </button>
      {enabled && (
        <button
          type="button"
          className="btn btn-secondary"
          disabled={busy || !password}
          onClick={onRevoke}
        >
          {t("settings.account.recovery_key.revoke")}
        </button>
      )}
    </div>
  );
}
