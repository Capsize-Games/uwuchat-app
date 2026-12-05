import { useState } from "react";
import type { FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { recoverPassword, RecoveryKeyRequestError } from "../api/recoveryKey";
import type { RecoveryPasswordValues } from "../components/auth/RecoveryPasswordFields";

export function usePasswordRecovery(onRecovered: (key: string) => void) {
  const { t } = useTranslation();
  const [values, setValues] = useState<RecoveryPasswordValues>({ email: "", recoveryKey: "", password: "", confirmation: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const update = (field: keyof RecoveryPasswordValues, value: string) => setValues((old) => ({ ...old, [field]: value }));
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setError("");
    if (values.password !== values.confirmation) { setError(t("auth.password_recovery.password_mismatch")); return; }
    setBusy(true);
    try {
      const result = await recoverPassword(values.email.trim(), values.recoveryKey.trim(), values.password);
      setValues({ email: "", recoveryKey: "", password: "", confirmation: "" }); onRecovered(result.recovery_key);
    } catch (caught) { setError(caught instanceof RecoveryKeyRequestError && caught.status === 400 ? t("auth.password_recovery.invalid_credentials") : t("auth.password_recovery.error")); }
    finally { setBusy(false); }
  };
  return { values, update, submit, busy, error, t };
}
