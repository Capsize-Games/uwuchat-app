import styles from "./ModelChoice.module.css";

interface Props {
  baseUrl: string;
  setBaseUrl: (v: string) => void;
}

export default function OllamaAddressField(props: Props) {
  return (
    <details>
      <summary>Advanced: Ollama address</summary>
      <p className={styles.hint}>
        This is where Ollama lives on this computer. Most
        people can leave it as it is. Only change it if you
        moved Ollama to a different place on this computer
        or your home network.
      </p>
      <label className={styles.field}>
        <span>Ollama address</span>
        <input value={props.baseUrl}
          placeholder="http://127.0.0.1:11434"
          onChange={(e) => props.setBaseUrl(e.target.value)} />
      </label>
    </details>
  );
}
