import { useEffect, useRef } from "react";
import OllamaAddressField from "./OllamaAddressField";
import OllamaStatus from "./OllamaStatus";
import styles from "./ModelChoice.module.css";

interface Props {
  baseUrl: string;
  setBaseUrl: (v: string) => void;
  model: string;
  setModel: (v: string) => void;
  models: string[];
  found: boolean | null;
  busy: boolean;
  onCheck: (url: string) => void;
}

export default function OllamaChoice(props: Props) {
  const { baseUrl, setBaseUrl, model, setModel } = props;
  const { models, found, busy, onCheck } = props;
  const tried = useRef(false);
  useEffect(() => {
    if (tried.current) return;
    tried.current = true;
    onCheck(baseUrl);
  }, [baseUrl, onCheck]);
  return (
    <div className={styles.fields}>
      <p className={styles.hint}>
        Runs on this computer with Ollama, a free program that
        holds the AI model. Your chats stay on this computer.
      </p>
      <OllamaAddressField baseUrl={baseUrl}
        setBaseUrl={setBaseUrl} />
      <button type="button" disabled={busy}
        onClick={() => onCheck(baseUrl)}>
        {busy ? "Looking…" : "Look for Ollama"}
      </button>
      <OllamaStatus model={model} setModel={setModel}
        models={models} found={found} />
    </div>
  );
}
