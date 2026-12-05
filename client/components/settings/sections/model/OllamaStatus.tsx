import OllamaNoModels from "./OllamaNoModels";
import styles from "./ModelChoice.module.css";

interface Props {
  model: string;
  setModel: (v: string) => void;
  models: string[];
  found: boolean | null;
}

export default function OllamaStatus(props: Props) {
  const { model, setModel, models, found } = props;
  if (found === false) {
    return (
      <p className={styles.hint}>
        Ollama not found. Make sure Ollama is open, then look
        again. New to this?{" "}
        <a href="https://ollama.com/download" target="_blank"
          rel="noreferrer">Download Ollama</a>
        {" "}— it is free — then come back here.
      </p>
    );
  }
  if (found && models.length > 0) {
    return (
      <label className={styles.field}>
        <span>Model</span>
        <select value={model}
          onChange={(e) => setModel(e.target.value)}>
          {models.map((m) => <option key={m} value={m}>{m}</option>)}
        </select>
      </label>
    );
  }
  if (found) return <OllamaNoModels />;
  return null;
}
