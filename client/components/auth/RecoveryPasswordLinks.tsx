import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

export default function RecoveryPasswordLinks() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  return <p className="text-center text-secondary small mt-3 mb-0">
    <a href="/forgot-password" className="auth-link" onClick={(event) => { event.preventDefault(); navigate("/forgot-password"); }}>
      {t("auth.password_recovery.email_reset_link")}
    </a>
  </p>;
}
