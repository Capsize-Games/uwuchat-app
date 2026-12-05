import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { LanguageStep } from "./LanguageStep";
import { NameStep } from "./NameStep";
import { VerifyEmailStep } from "./VerifyEmailStep";
import { UwuLogo } from "../auth/UwuLogo";
import { useLocalNode } from "../../hooks/useLocalNode";
import type { UserProfile } from "../../api/user";
import type { Step } from "./stepTypes";
import { initialStep, visibleStepsFor } from "./stepTypes";
import styles from "./SetupWizard.module.css";

interface Props {
  user: UserProfile | null;
  onSave: (values: Partial<UserProfile>) => Promise<boolean>;
  onComplete: () => Promise<void>;
}

export function SetupWizard({ user, onSave, onComplete }: Props) {
  const { t } = useTranslation();
  const localNode = useLocalNode();
  const isLocal = localNode === true;
  const [step, setStep] = useState<Step>(() => initialStep(user));
  const [lang, setLang] = useState(user?.preferred_language ?? "en");
  const [completeError, setCompleteError] = useState(false);
  const visibleSteps = visibleStepsFor(isLocal);
  const currentIdx = visibleSteps.indexOf(step);
  const STEP_TITLES: Record<Step, string> = {
      name: t("setup.step_titles.name"),
      language: t("setup.step_titles.language"),
    "verify-email": t("setup.step_titles.verify_email"),
  };

  const advance = () => {
    const idx = visibleSteps.indexOf(step);
    if (idx < visibleSteps.length - 1) { setStep(visibleSteps[idx + 1]); return; }
    handleComplete();
  };

  const handleComplete = useCallback(async () => {
    sessionStorage.removeItem("uwuchat_continue_wizard");
    setCompleteError(false);
    try { await onComplete(); } catch { setCompleteError(true); }
  }, [onComplete]);

  // Pick the starting step once we know whether this copy runs
  // on the person's own computer. A saved name and language
  // start on the language step there, never on the email check
  // that a local copy does not show.
  const placedRef = useRef(false);
  useEffect(() => {
    if (localNode === null || placedRef.current) return;
    placedRef.current = true;
    setStep(initialStep(user, localNode));
  }, [localNode, user]);

  const errorWords = t(
    "setup.wizard.complete_error",
    "Something went wrong finishing setup. Please try again.",
  );
  const errorBox = completeError ? (
    <div className={styles.errorBox}>
      <span>{errorWords}</span>
      <button
        onClick={() => { void handleComplete(); }}
        className={styles.retryBtn}
      >
        {t("setup.wizard.retry", "Retry")}
      </button>
    </div>
  ) : null;

  const ready = localNode !== null && currentIdx >= 0;
  if (!ready) {
    return (
      <div className={styles.overlay}>
        <div className={styles.card}>
          <div className={styles.logoWrap}>
            <UwuLogo size={22} />
          </div>
          {errorBox ?? (
            <p className={styles.loadingText}>
              {t("setup.wizard.loading", "Loading...")}
            </p>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className={styles.overlay}>
      <div className={styles.card}>
        <div className={styles.logoWrap}><UwuLogo size={22} /></div>
        <div className={styles.stepMeta}>
          <div className={styles.stepHeader}>
            <span className={styles.stepLabel}>{t("setup.wizard.step_of", { step: currentIdx + 1, total: visibleSteps.length })}</span>
            <div className={styles.progressDots}>
              {visibleSteps.map((s, i) => (
                <div key={s} className={i <= currentIdx ? styles.progressDotActive : styles.progressDotInactive} />
              ))}
            </div>
          </div>
          <h2 className={styles.stepTitle}>{STEP_TITLES[step]}</h2>
        </div>

        {errorBox}

        {step === "name" && <NameStep onSave={async (name) => { const ok = await onSave({ display_name: name }); if (ok) advance(); }} onSkip={advance} />}
        {step === "language" && <LanguageStep value={lang} onChange={setLang} onNext={async () => { const ok = await onSave({ preferred_language: lang }); if (ok) advance(); }} onSkip={isLocal ? advance : undefined} />}
        {step === "verify-email" && <VerifyEmailStep onDone={advance} />}
      </div>
    </div>
  );
}
