"""Restrict the transcript page to its packaged local assets."""

from pathlib import Path

from PySide6.QtWebEngineCore import QWebEngineUrlRequestInterceptor


class LocalOnlyRequests(QWebEngineUrlRequestInterceptor):
    def __init__(self, asset_root: Path) -> None:
        super().__init__()
        self.asset_root = asset_root.resolve()

    def interceptRequest(self, info) -> None:
        url = info.requestUrl()
        path = Path(url.toLocalFile()).resolve() if url.isLocalFile() else None
        allowed_qt_resource = url.scheme() == "qrc" and url.path().startswith("/qtwebchannel/")
        allowed_asset = url.scheme() == "file" and path and path.is_relative_to(self.asset_root)
        allowed_data = url.scheme() == "data"
        if not allowed_qt_resource and not allowed_asset and not allowed_data:
            info.block(True)


__all__ = ["LocalOnlyRequests"]
