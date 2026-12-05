"""Navigation policy for the packaged transcript renderer."""

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile


class LocalTranscriptPage(QWebEnginePage):
    def __init__(self, profile: QWebEngineProfile, asset_root: Path, parent=None) -> None:
        super().__init__(profile, parent)
        self.asset_root = asset_root.resolve()

    def acceptNavigationRequest(self, url: QUrl, navigation_type, is_main_frame: bool) -> bool:
        if url.scheme() == "file":
            return Path(url.toLocalFile()).resolve().is_relative_to(self.asset_root)
        if (navigation_type == QWebEnginePage.NavigationType.NavigationTypeLinkClicked
                and url.scheme() == "https"):
            QDesktopServices.openUrl(url)
        return False


__all__ = ["LocalTranscriptPage"]
