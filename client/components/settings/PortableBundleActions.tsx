import { useRef } from "react";
import Button from "react-bootstrap/Button";
import styles from "./PortableCompanionDialog.module.css";

interface PortableBundleActionsProps {
  disabled: boolean;
  canExport: boolean;
  onExport: () => void;
  onImport: (file?: File) => void;
}

export default function PortableBundleActions({
  disabled,
  canExport,
  onExport,
  onImport,
}: PortableBundleActionsProps) {
  const fileRef = useRef<HTMLInputElement>(null);
  return (
    <div className={styles.actions}>
      <Button variant="primary" onClick={onExport}
        disabled={disabled || !canExport}>Export UwU</Button>
      <Button variant="outline-secondary"
        onClick={() => fileRef.current?.click()}
        disabled={disabled}>Import bundle</Button>
      <input ref={fileRef} className={styles.fileInput} type="file"
        accept="application/json,.json"
        onChange={(event) => onImport(event.target.files?.[0])} />
    </div>
  );
}
