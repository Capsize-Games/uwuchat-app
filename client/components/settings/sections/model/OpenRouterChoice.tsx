import styles from "./ModelChoice.module.css";

interface Props {
  model: string;
  setModel: (v: string) => void;
  apiKey: string;
  setApiKey: (v: string) => void;
  hasSavedKey: boolean;
}

export default function OpenRouterChoice(props: Props) {
  const { model, setModel, apiKey, setApiKey, hasSavedKey } = props;
  return (
    <div className={styles.fields}>
      <p className={styles.hint}>
        Runs online through OpenRouter. You need your own key —
        a short code OpenRouter gives you. Your chats go to
        OpenRouter so it can answer them.
      </p>
      <p className={styles.hint}>
        No key yet?{" "}
        <a href="https://openrouter.ai" target="_blank"
          rel="noreferrer">Go to openrouter.ai</a>
        , make an account, and create a key. Then paste it here.
      </p>
      <label className={styles.field}>
        <span>Your OpenRouter key</span>
        <input type="password" value={apiKey} autoComplete="off"
          placeholder={
            hasSavedKey ? "Key saved — paste to change it"
              : "Paste your key"
          }
          onChange={(e) => setApiKey(e.target.value)} />
      </label>
      <label className={styles.field}>
        <span>Model name (you can leave this blank)</span>
        <input value={model}
          placeholder="meta/muse-spark-1.3-contributor"
          onChange={(e) => setModel(e.target.value)} />
      </label>
      <p className={styles.hint}>
        Blank uses the usual one shown above.
      </p>
    </div>
  );
}
