import { useState } from "react";
import styles from "./ModelChoice.module.css";

const PULL_LINE = "ollama pull llama3.2";

export default function OllamaNoModels() {
  const [copied, setCopied] = useState(false);
  const copy = async (): Promise<void> => {
    try {
      await navigator.clipboard.writeText(PULL_LINE);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };
  return (
    <div className={styles.fields}>
      <p className={styles.hint}>
        Ollama is there, but it has no models yet. Add a small
        starter model, then look again:
      </p>
      <p className={styles.hint}>
        1. Open the command app on this computer (Terminal).
      </p>
      <p className={styles.hint}>
        2. Paste this line and press Enter:
      </p>
      <div className={styles.codeRow}>
        <code>{PULL_LINE}</code>
        <button type="button" onClick={copy}>
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <p className={styles.hint}>
        3. Wait for it to finish, then press Look for Ollama
        above. More about this model:{" "}
        <a href="https://ollama.com/library/llama3.2"
          target="_blank" rel="noreferrer">llama3.2 on Ollama</a>
      </p>
    </div>
  );
}
