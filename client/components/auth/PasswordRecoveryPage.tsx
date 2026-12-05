import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { PublicShell } from "../layout/PublicShell";
import pageStyles from "./AuthShared.module.css";
import PasswordRecoveryForm from "./PasswordRecoveryForm";
import RecoveryKeyReveal from "./RecoveryKeyReveal";
import RecoveryPasswordLinks from "./RecoveryPasswordLinks";

export default function PasswordRecoveryPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [replacementKey, setReplacementKey] = useState<string | null>(null);
  const done = () => navigate("/login?reset=1", { replace: true });

  return (
    <PublicShell>
      <div className={`auth-page ${pageStyles.page}`}>
        <div className={`auth-card ${pageStyles.cardSm}`}>
          {replacementKey ? (
            <>
              <p>{t("auth.password_recovery.password_changed")}</p>
              <RecoveryKeyReveal recoveryKey={replacementKey} onDone={done} />
            </>
          ) : (
            <>
              <h1 className="auth-title">
                {t("auth.password_recovery.title")}
              </h1>
              <p className="text-secondary small">
                {t("auth.password_recovery.description")}
              </p>
              <PasswordRecoveryForm onRecovered={setReplacementKey} />
              <RecoveryPasswordLinks />
            </>
          )}
        </div>
      </div>
    </PublicShell>
  );
}
