import { useTranslation } from "react-i18next";

export interface RecoveryPasswordValues {
  email: string;
  recoveryKey: string;
  password: string;
  confirmation: string;
}

interface RecoveryPasswordFieldsProps {
  values: RecoveryPasswordValues;
  onChange: (field: keyof RecoveryPasswordValues, value: string) => void;
}

const fields: Array<{ field: keyof RecoveryPasswordValues; label: string; type: string; autoComplete: string; minLength?: number }> = [
  { field: "email", label: "email", type: "email", autoComplete: "email" },
  { field: "recoveryKey", label: "key", type: "password", autoComplete: "off" },
  { field: "password", label: "new_password", type: "password", autoComplete: "new-password", minLength: 8 },
  { field: "confirmation", label: "confirm_password", type: "password", autoComplete: "new-password", minLength: 8 },
];

export default function RecoveryPasswordFields({ values, onChange }: RecoveryPasswordFieldsProps) {
  const { t } = useTranslation();
  return <>{fields.map(({ field, label, type, autoComplete, minLength }) => {
    const id = `recovery-${field}`;
    return <div className="mb-3" key={field}>
      <label htmlFor={id} className="form-label text-secondary small">{t(`auth.password_recovery.${label}`)}</label>
      <input id={id} type={type} className="form-control auth-input" autoComplete={autoComplete} autoCapitalize={field === "recoveryKey" ? "none" : undefined} spellCheck={field === "recoveryKey" ? false : undefined} minLength={minLength} value={values[field]} onChange={(event) => onChange(field, event.target.value)} required />
    </div>;
  })}</>;
}
