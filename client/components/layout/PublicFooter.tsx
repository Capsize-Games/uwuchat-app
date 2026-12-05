import { useTranslation } from "react-i18next";
import {
  GITHUB_URL,
  type PublicGo,
} from "./publicShellConstants";
import styles from "./PublicShell.module.css";

const YEAR = new Date().getFullYear();

interface PublicFooterProps {
  go: PublicGo;
}

export function PublicFooter({ go }: PublicFooterProps) {
  const { t } = useTranslation();
  return (
    <footer className={styles.footer}>
      <div className={styles.footerInner}>
        <span>{t("publicNav.copyright", { year: YEAR })}</span>
        <div className={styles.footerLinks}>
          <a href={GITHUB_URL} target="_blank"
            rel="noreferrer">
            GitHub
          </a>
          <a href="/terms" onClick={go("/terms")}>
            {t("publicNav.terms")}
          </a>
          <a href="/privacy" onClick={go("/privacy")}>
            {t("publicNav.privacy")}
          </a>
          <a href="/data-request"
            onClick={go("/data-request")}>
            {t("publicNav.data_request")}
          </a>
        </div>
      </div>
    </footer>
  );
}
