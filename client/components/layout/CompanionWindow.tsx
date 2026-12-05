import { useNavigate } from "react-router-dom";
import { MainContent } from "../MainContent";
import { useLayoutPrefs } from "../../hooks/useLayoutPrefs";
import styles from "./CompanionWindow.module.css";

interface CompanionWindowProps {
  onCreateUwu: () => void;
  connecting: boolean;
  connectError: string | null;
}

export default function CompanionWindow({
  onCreateUwu,
  connecting,
  connectError,
}: CompanionWindowProps) {
  const navigate = useNavigate();
  const { chatbotId, setChatbotId, ttsOn, setTtsOn, sttOn, setSttOn } = useLayoutPrefs();

  return (
    <main className={styles.window}>
      <header className={styles.toolbar}>
        <strong>UwUChat</strong>
        <div className={styles.controls}>
          <button
            type="button"
            onClick={() => window.dispatchEvent(new Event("uwuchat:toggle-contacts"))}
          >
            Choose UwU
          </button>
          <button type="button" onClick={() => navigate("/")}>Open full chat</button>
        </div>
      </header>
      <div className={styles.content}>
        <MainContent
          chatbotId={chatbotId}
          onSelectChatbot={setChatbotId}
          ttsOn={ttsOn}
          onToggleTts={() => setTtsOn(!ttsOn)}
          sttOn={sttOn}
          onToggleStt={() => setSttOn(!sttOn)}
          onCreateUwu={onCreateUwu}
          connecting={connecting}
          connectError={connectError}
        />
      </div>
    </main>
  );
}
