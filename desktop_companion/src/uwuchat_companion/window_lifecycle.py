"""Native window controls and asynchronous close behavior."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from .companion_settings import save_stay_on_top


def should_hide_to_tray(tray_visible: bool, quit_requested: bool) -> bool:
    """Return whether closing should hide instead of exiting."""
    return tray_visible and not quit_requested


class CompanionWindowLifecycle:
    """Keep bubble, tray, Escape, and worker shutdown behavior together."""

    def _set_topmost(self, enabled: bool) -> None:
        save_stay_on_top(self._base_path, enabled)
        was_visible = self.isVisible()
        flags = self.windowFlags()
        hint = Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags | hint if enabled else flags & ~hint)
        if was_visible:
            self.show()

    def _tray_activated(self, reason) -> None:
        reasons = QSystemTrayIcon.ActivationReason
        if reason in {reasons.Trigger, reasons.DoubleClick}:
            self.show_chat()

    def show_chat(self) -> None:
        self._bubble.hide()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def collapse(self) -> None:
        self.hide()
        self._bubble.show()

    def handle_command(self, command: str) -> None:
        if command == "quit":
            self._quit()
        elif command == "background":
            self.collapse()
        elif command == "toggle" and self.isVisible():
            self.collapse()
        else:
            self.show_chat()

    def _quit(self) -> None:
        self._quit_requested = True
        self.close()

    def _worker_finished(self, worker) -> None:
        self._workers.discard(worker)
        if self._send_worker is worker:
            self._send_worker = None
        if self._close_when_idle and not self._workers:
            self._finish_quit()

    def closeEvent(self, event) -> None:
        if self._quit_requested and self._workers:
            event.ignore()
            self._close_when_idle = True
            self.hide()
            self._bubble.hide()
            return
        if should_hide_to_tray(self._tray.isVisible(), self._quit_requested):
            event.ignore()
            self.collapse()
            return
        event.accept()
        self._tray.hide()
        QApplication.instance().quit()

    def _finish_quit(self) -> None:
        self._tray.hide()
        self._bubble.close()
        self.close()


__all__ = ["CompanionWindowLifecycle", "should_hide_to_tray"]
