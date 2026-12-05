import type { ModelChoiceId } from "../../../../api/modelSetup";
import styles from "./ModelChoice.module.css";

const CHOICES: [ModelChoiceId, string][] = [
  ["ollama", "On this computer (Ollama)"],
  ["openrouter", "Online (OpenRouter)"],
  ["none", "Not set up yet"],
];

interface Props {
  choice: ModelChoiceId;
  setChoice: (v: ModelChoiceId) => void;
  disabled: boolean;
}

export default function ModelChoiceRadios(props: Props) {
  return (
    <>
      {CHOICES.map(([id, label]) => (
        <label key={id} className={styles.row}>
          <input type="radio" name="model-choice"
            checked={props.choice === id} disabled={props.disabled}
            onChange={() => props.setChoice(id)} />
          <span>{label}</span>
        </label>
      ))}
    </>
  );
}
