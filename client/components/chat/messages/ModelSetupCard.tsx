import styles from "./ModelSetupCard.module.css";

function openModelSettings(): void {
  window.dispatchEvent(
    new CustomEvent("airunner:open-settings-section", {
      detail: { section: "model" },
    }),
  );
}

export default function ModelSetupCard() {
  return (
    <div className={styles.outer}>
      <div className={styles.card}>
        <div className={styles.emoji}>✨</div>
        <p className={styles.title}>Pick how UwUChat thinks</p>
        <p className={styles.text}>
          Chat needs an AI model before it can reply. It can run
          on this computer, or online with your own key. It only
          takes a minute, and you can change it later.
        </p>
        <button type="button" className={styles.btn}
          onClick={openModelSettings}>
          Set up the AI model
        </button>
      </div>
    </div>
  );
}
