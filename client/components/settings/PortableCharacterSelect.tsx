import type { PortableCharacter } from "../../api/portable";
import styles from "./PortableCompanionDialog.module.css";

interface PortableCharacterSelectProps {
  characters: PortableCharacter[];
  selected: string;
  onSelect: (portableId: string) => void;
  disabled: boolean;
}

export default function PortableCharacterSelect({
  characters,
  selected,
  onSelect,
  disabled,
}: PortableCharacterSelectProps) {
  return (
    <>
      <label className={styles.label} htmlFor="portable-character">UwU</label>
      <select id="portable-character" className={styles.select}
        value={selected}
        onChange={(event) => onSelect(event.target.value)}
        disabled={disabled || characters.length === 0}>
        {characters.length === 0 && (
          <option value="">No portable UwUs found</option>
        )}
        {characters.map((item) => <option
          key={item.portable_id}
          value={item.portable_id}
        >
          {item.name || item.botname}
        </option>)}
      </select>
    </>
  );
}
