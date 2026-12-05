import { useCallback, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { PublicFooter } from "./PublicFooter";
import { PublicNav } from "./PublicNav";
import type {
  PublicGo,
  PublicNavEvent,
} from "./publicShellConstants";
import styles from "./PublicShell.module.css";

interface PublicShellProps {
  children: ReactNode;
  contentClass?: string;
  stickyFooter?: boolean;
}

export function PublicShell({
  children,
  contentClass,
  stickyFooter = true,
}: PublicShellProps) {
  const navigate = useNavigate();
  const go: PublicGo = useCallback(
    (path: string) => (e: PublicNavEvent) => {
      e.preventDefault();
      navigate(path);
    },
    [navigate],
  );
  const baseContent = stickyFooter
    ? styles.content
    : styles.contentNoSticky;
  const extra = contentClass ? ` ${contentClass}` : "";
  const contentClassName = `${baseContent}${extra}`;
  const pageSuffix = stickyFooter
    ? " public-shell--sticky"
    : ` ${styles.scrollPage}`;
  return (
    <div className={`${styles.page}${pageSuffix}`}>
      <PublicNav go={go} />
      <div className={contentClassName}>{children}</div>
      <PublicFooter go={go} />
    </div>
  );
}
