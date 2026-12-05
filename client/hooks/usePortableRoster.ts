import { useEffect, useState } from "react";
import {
  listPortableCharacters,
  type PortableCharacter,
} from "../api/portable";

export function usePortableRoster(
  show: boolean,
  selectedChatbotId: number | null,
) {
  const [characters, setCharacters] = useState<PortableCharacter[]>([]);
  const [selected, setSelected] = useState("");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!show) return;
    let active = true;
    setLoading(true);
    setMessage("");
    listPortableCharacters()
      .then((result) => {
        if (!active) return;
        const items = Array.isArray(result.characters)
          ? result.characters
          : [];
        setCharacters(items);
        const current = items.find(
          (item) => item.chatbot_id === selectedChatbotId,
        );
        setSelected(current?.portable_id ?? items[0]?.portable_id ?? "");
      })
      .catch(() => {
        if (active) setMessage("Could not load portable UwUs.");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [show, selectedChatbotId]);

  return { characters, selected, setSelected, loading, message };
}
