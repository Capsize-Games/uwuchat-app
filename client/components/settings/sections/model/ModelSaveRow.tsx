import styles from "../ModelSettingsSection.module.css";

interface Props {
  busy: boolean;
  disabled: boolean;
  note: string;
  onSave: () => void;
}

export default function ModelSaveRow(props: Props) {
  return (
    <>
      <div>
        <button type="button" className={styles.saveBtn}
          disabled={props.busy || props.disabled}
          onClick={props.onSave}>
          {props.busy ? "Saving…" : "Save"}
        </button>
      </div>
      {props.note && <p className={styles.hint}>{props.note}</p>}
    </>
  );
}
