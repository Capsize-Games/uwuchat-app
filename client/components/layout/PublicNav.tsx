import { BotMessageSquare } from "lucide-react";
import { useTranslation } from "react-i18next";
import { LanguageSwitcher } from "./LanguageSwitcher";
import {
  GITHUB_URL,
  type PublicGo,
} from "./publicShellConstants";
import styles from "./PublicShell.module.css";

interface PublicNavProps {
  go: PublicGo;
}

export function PublicNav({ go }: PublicNavProps) {
  const { t } = useTranslation();
  return (
    <nav className={styles.nav}>
      <a href="/" className={styles.brand} onClick={go("/")}>
        <BotMessageSquare size={20} color="var(--bs-primary)" />
        <span>UwUChat</span>
      </a>
      <div className={styles.navActions}>
        <LanguageSwitcher />
        <a href="/#get-it" className={styles.navLink}>
          {t("publicNav.download", {
            defaultValue: "Download",
          })}
        </a>
        <a href={GITHUB_URL} className={styles.navLink}
          target="_blank" rel="noreferrer">
          {t("publicNav.docs", { defaultValue: "Docs" })}
        </a>
        <a href={GITHUB_URL} className={styles.navLink}
          target="_blank" rel="noreferrer">
          GitHub
        </a>
      </div>
    </nav>
  );
}
