import { useState } from "react";
import type { FormEvent } from "react";
import { useTranslation } from "react-i18next";
import type { RecoveryKeyControls } from "../../../hooks/useRecoveryKeySettings";
import RecoveryKeyActions from "./RecoveryKeyActions";

export default function RecoveryKeyCredentialForm({ recovery }: { recovery: RecoveryKeyControls }) {
  const { t } = useTranslation();
  const [password, setPassword] = useState("");
  const enabled = recovery.status?.enabled ?? false;
  const action = enabled ? "rotate" : "create";
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    await recovery.runAction(action, password);
    setPassword("");
  };
  const revoke = async () => {
    await recovery.runAction("revoke", password);
    setPassword("");
  };
  return (
    <form onSubmit={submit}>
      <label htmlFor="recovery-current-password" className="form-label">{t("settings.account.recovery_key.current_password")}</label>
      <input id="recovery-current-password" className="form-control auth-input mb-3" type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} required />
      <RecoveryKeyActions enabled={enabled} busy={recovery.busy || recovery.loading || !recovery.status} password={password} action={action} onRevoke={revoke} />
    </form>
  );
}
