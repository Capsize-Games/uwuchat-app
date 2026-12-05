import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { PublicShell } from "../layout/PublicShell";
import styles from "./LandingPage.module.css";

const GITHUB_URL = "https://github.com/Capsize-Games/uwuchat-oss";
const DOWNLOAD_URL =
  "https://github.com/Capsize-Games/uwuchat-oss/releases/download/" +
  "local-node-v0.1.0/UwUChat-LocalNode-0.1.0-x86_64.AppImage";

// Owner-confirmed donation address (ETH only, 2026-11-01).
const DONATE_ETH_ADDRESS =
  "0x4897273460cbE91Fc0a843c53AAf7737b5f5Fa29";

interface Section {
  id: string;
  blocks: ReactNode[];
}

type ListFn = (key: string) => string[];
type TextFn = (key: string) => string;

function listBlock(items: string[], key: string): ReactNode {
  return (
    <ul key={key} className={styles.list}>
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  );
}

function paragraphBlocks(lines: string[]): ReactNode[] {
  return lines.map((line) => (
    <p key={line} className={styles.body}>{line}</p>
  ));
}

function buildTopSections(t: TextFn, list: ListFn): Section[] {
  return [
    {
      id: "what",
      blocks: [
        <h2 key="a">{t("landing.what.is_heading")}</h2>,
        listBlock(list("landing.what.is"), "is"),
        <h2 key="b">{t("landing.what.is_not_heading")}</h2>,
        listBlock(list("landing.what.is_not"), "is-not"),
      ],
    },
    {
      id: "runs",
      blocks: [
        <h2 key="a">{t("landing.runs.heading")}</h2>,
        <dl key="b" className={styles.rows}>
          <dt>{t("landing.runs.local_label")}</dt>
          <dd>{t("landing.runs.local")}</dd>
          <dt>{t("landing.runs.cloud_label")}</dt>
          <dd>{t("landing.runs.cloud")}</dd>
        </dl>,
      ],
    },
    {
      id: "data",
      blocks: [
        <h2 key="a">{t("landing.data.heading")}</h2>,
        ...paragraphBlocks(list("landing.data.body")),
      ],
    },
  ];
}

function buildBottomSections(t: TextFn, list: ListFn): Section[] {
  return [
    {
      id: "social",
      blocks: [
        <h2 key="a">{t("landing.social.heading")}</h2>,
        ...paragraphBlocks(list("landing.social.body")),
      ],
    },
    {
      id: "get-it",
      blocks: [
        <h2 key="a">{t("landing.get.heading")}</h2>,
        <p key="b" className={styles.body}>{t("landing.get.body")}</p>,
        <p key="donate" className={styles.body}>
          {t("landing.get.donate_label")}{" "}
          <code>{DONATE_ETH_ADDRESS}</code>
        </p>,
        <p key="e" className={styles.body}>
          {t("landing.get.license")}
        </p>,
        <p key="c" className={styles.body}>
          {t("landing.get.linux_note")}
        </p>,
        <a key="d" href={GITHUB_URL}>{t("landing.get.source")}</a>,
      ],
    },
    {
      id: "limits",
      blocks: [
        <h2 key="a">{t("landing.limits.heading")}</h2>,
        listBlock(list("landing.limits.items"), "items"),
      ],
    },
  ];
}

export default function LandingPage() {
  const { t } = useTranslation();
  const list: ListFn = (key) =>
    t(key, { returnObjects: true }) as string[];
  const sections = [
    ...buildTopSections(t, list),
    ...buildBottomSections(t, list),
  ];
  return (
    <PublicShell stickyFooter={false}>
      <div className={styles.page}>
        <section className={styles.section}>
          <h1 className={styles.title}>{t("landing.title")}</h1>
          {paragraphBlocks(list("landing.intro"))}
          <div className={styles.actions}>
            <a
              className={styles.actionPrimary}
              href={DOWNLOAD_URL}
              aria-describedby="dl-status"
            >
              {t("landing.download")}
            </a>
            <a className={styles.actionLink} href={GITHUB_URL}>
              {t("landing.docs")}
            </a>
          </div>
          <p id="dl-status" className={styles.body}>
            {t("landing.status_linux")}
          </p>
        </section>
        {sections.map((section) => (
          <section
            key={section.id}
            id={section.id}
            className={styles.section}
          >
            {section.blocks}
          </section>
        ))}
      </div>
    </PublicShell>
  );
}
