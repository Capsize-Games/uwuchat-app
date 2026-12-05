import { useModelSetup } from "../../../hooks/useModelSetup";
import { useModelSave } from "../../../hooks/useModelSave";
import ModelChoiceRadios from "./model/ModelChoiceRadios";
import ModelSaveRow from "./model/ModelSaveRow";
import OllamaChoice from "./model/OllamaChoice";
import OpenRouterChoice from "./model/OpenRouterChoice";
import styles from "./ModelSettingsSection.module.css";

export default function ModelSettingsSection() {
  const s = useModelSetup();
  const save = useModelSave(s);
  if (s.load === "loading") return <p>Loading…</p>;
  if (s.load === "not-local") {
    return (
      <div className={styles.wrap}>
        <h3 className={styles.title}>AI model</h3>
        <p>This choice is only in the app on your computer.</p>
      </div>);
  }
  const off = Boolean(s.saved?.env_managed);
  return (
    <div className={styles.wrap}>
      <h3 className={styles.title}>AI model</h3>
      <p className={styles.hint}>
        Pick how UwUChat thinks. You can change this any time.</p>
      {off && (
        <p className={styles.hint}>A model was set up outside
          the app, so this screen is off. Chat uses that model.</p>
      )}
      <ModelChoiceRadios choice={s.choice}
        setChoice={s.setChoice} disabled={off} />
      {s.choice === "ollama" && (
        <OllamaChoice baseUrl={s.baseUrl} setBaseUrl={s.setBaseUrl}
          model={s.model} setModel={s.setModel} models={s.models}
          found={s.found} busy={s.busy} onCheck={s.check} />
      )}
      {s.choice === "openrouter" && (
        <OpenRouterChoice model={s.model} setModel={s.setModel}
          apiKey={s.key} setApiKey={s.setKey}
          hasSavedKey={Boolean(s.saved?.has_api_key)} />
      )}
      {s.choice === "none" && (
        <p className={styles.hint}>Chat will not reply until you
          pick one of the choices above.</p>
      )}
      <ModelSaveRow busy={s.busy} disabled={off}
        note={s.note} onSave={save} />
    </div>
  );
}
