"""Expose only native message submission to the packaged composer UI."""

from PySide6.QtCore import QObject, Signal, Slot


MAX_MESSAGE_CHARS = 2000


class ComposerBridge(QObject):
    send_requested = Signal(str)
    cancel_requested = Signal()
    response_settings_requested = Signal(str)
    model_requested = Signal(str)
    models_refresh_requested = Signal()
    composer_height_changed = Signal(int)

    @Slot(str)
    def sendMessage(self, text: str) -> None:
        value = text.strip()
        if value and len(value) <= MAX_MESSAGE_CHARS:
            self.send_requested.emit(value)

    @Slot(str)
    def selectModel(self, model_id: str) -> None:
        value = model_id.strip()
        if len(value) <= 200:
            self.model_requested.emit(value)

    @Slot()
    def loadModels(self) -> None:
        self.models_refresh_requested.emit()

    @Slot()
    def cancelMessage(self) -> None:
        self.cancel_requested.emit()

    @Slot(str)
    def updateResponseSettings(self, effort: str) -> None:
        selected = str(effort).strip().lower()
        if selected in {"off", "low", "medium", "high"}:
            self.response_settings_requested.emit(selected)

    @Slot(int)
    def updateComposerHeight(self, height: int) -> None:
        self.composer_height_changed.emit(min(420, max(72, int(height))))


__all__ = ["ComposerBridge", "MAX_MESSAGE_CHARS"]
