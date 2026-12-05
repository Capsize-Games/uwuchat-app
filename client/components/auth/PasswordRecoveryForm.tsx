import { usePasswordRecovery } from "../../hooks/usePasswordRecovery";
import RecoveryPasswordFields from "./RecoveryPasswordFields";

export default function PasswordRecoveryForm({ onRecovered }: { onRecovered: (key: string) => void }) {
  const recovery = usePasswordRecovery(onRecovered);
  return <form onSubmit={recovery.submit}>
    <RecoveryPasswordFields values={recovery.values} onChange={recovery.update} />
    {recovery.error && <div className="alert alert-danger py-2" role="alert">{recovery.error}</div>}
    <button className="btn btn-primary w-100" type="submit" disabled={recovery.busy}>
      {recovery.busy ? recovery.t("auth.password_recovery.submitting") : recovery.t("auth.password_recovery.submit")}
    </button>
  </form>;
}
