import { useEffect, useState } from "react";
import { isWsConnected, onWsConnectionChange } from "@/features/api/WsApiClient";
import { getAvatarSrc } from "../../utils/avatar";
import styles from "./CompanionPresence.module.css";

interface CompanionPresenceProps {
  name: string;
  emoji: string;
  avatarImage: string | null;
  mood: string;
  moodEmoji: string;
  isOnline: boolean;
}

export default function CompanionPresence({
  name,
  emoji,
  avatarImage,
  mood,
  moodEmoji,
  isOnline,
}: CompanionPresenceProps) {
  const [connected, setConnected] = useState(isWsConnected);
  useEffect(() => {
    setConnected(isWsConnected());
    return onWsConnectionChange(setConnected);
  }, []);

  const imageSrc = getAvatarSrc(avatarImage);
  const presence = !connected ? "Reconnecting" : isOnline ? "Here" : "Away";
  return (
    <section className={styles.presence} aria-label={`${name}: ${presence}`}>
      <div className={styles.avatarFrame}>
        {imageSrc ? (
          <img src={imageSrc} alt="" className={styles.avatar} />
        ) : (
          <span className={styles.emojiAvatar} aria-hidden="true">{emoji}</span>
        )}
        <span
          className={`${styles.presenceDot} ${!connected ? styles.reconnecting : isOnline ? styles.online : styles.away}`}
          aria-hidden="true"
        />
      </div>
      <div className={styles.details}>
        <strong className={styles.name}>{name}</strong>
        <span className={styles.state}>
          <span>{presence}</span>
          {mood && <span className={styles.mood}>{moodEmoji} {mood}</span>}
        </span>
      </div>
    </section>
  );
}
