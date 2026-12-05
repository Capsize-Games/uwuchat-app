"""Native bridge for persisted transcript message actions."""

from PySide6.QtCore import QObject, Signal, Slot


class MessageActionsBridge(QObject):
    """Forward renderer delete requests to the native authenticated API."""

    delete_requested = Signal(int, int)

    @Slot(int, int)
    def deleteMessage(self, conversation_row_id: int,
                      visible_index: int) -> None:
        if conversation_row_id > 0 and visible_index >= 0:
            self.delete_requested.emit(conversation_row_id, visible_index)


__all__ = ["MessageActionsBridge"]
