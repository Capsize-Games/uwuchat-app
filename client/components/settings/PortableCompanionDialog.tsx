import Modal from "react-bootstrap/Modal";
import { usePortableRoster } from "../../hooks/usePortableRoster";
import { usePortableTransfer } from "../../hooks/usePortableTransfer";
import PortableBundleActions from "./PortableBundleActions";
import PortableCharacterSelect from "./PortableCharacterSelect";
import styles from "./PortableCompanionDialog.module.css";

interface PortableCompanionDialogProps {
  show: boolean;
  selectedChatbotId: number | null;
  onHide: () => void;
}

export default function PortableCompanionDialog({
  show,
  selectedChatbotId,
  onHide,
}: PortableCompanionDialogProps) {
  const roster = usePortableRoster(show, selectedChatbotId);
  const transfer = usePortableTransfer(roster.characters);
  const busy = roster.loading || transfer.busy;

  return (
    <Modal show={show} onHide={onHide} centered
      contentClassName={styles.modal}>
      <Modal.Header closeButton>
        <Modal.Title>Export or import a UwU</Modal.Title>
      </Modal.Header>
      <Modal.Body>
        <p>
          Export this UwUChat character’s core identity, shared memory, and
          attributed UwUChat chat history. Import the bundle into another
          UwUChat instance.
        </p>
        <p className={styles.notice}>
          Room configuration and tool grants are excluded. The file contains
          private chat and memory data; store it securely.
        </p>
        <PortableCharacterSelect
          characters={roster.characters}
          selected={roster.selected}
          onSelect={roster.setSelected}
          disabled={busy}
        />
        <PortableBundleActions
          disabled={busy}
          canExport={Boolean(roster.selected)}
          onExport={() => transfer.exportCharacter(roster.selected)}
          onImport={(file) => transfer.importFile(file)}
        />
        {roster.message && (
          <p className={styles.status} role="status">{roster.message}</p>
        )}
        {transfer.message && (
          <p className={styles.status} role="status">{transfer.message}</p>
        )}
      </Modal.Body>
    </Modal>
  );
}
