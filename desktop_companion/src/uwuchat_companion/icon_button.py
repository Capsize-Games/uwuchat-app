"""Accessible Qt tool button rendered with an approved Lucide icon."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPalette, QPixmap
from PySide6.QtWidgets import QToolButton

from .lucide_icons import svg_icon


class IconButton(QToolButton):
    """Provide an icon control with a tooltip and accessible name."""

    def __init__(self, icon_name: str, accessible_name: str,
                 primary: bool = False, parent=None,
                 compact: bool = False) -> None:
        super().__init__(parent)
        self.icon_name = icon_name
        self.primary = primary
        self.setAccessibleName(accessible_name)
        self.setToolTip(accessible_name)
        self.setAutoRaise(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        button_size = 32 if compact else 44
        icon_size = 16 if compact else 22
        self.setFixedSize(button_size, button_size)
        self.setIconSize(QSize(icon_size, icon_size))
        self.refresh_icon()

    def refresh_icon(self, color: str | None = None) -> None:
        if color is None:
            role = QPalette.ColorRole.Highlight if self.primary else QPalette.ColorRole.Text
            color = self.palette().color(role).name()
        pixmap = QPixmap()
        pixmap.loadFromData(svg_icon(self.icon_name, color), "SVG")
        self.setIcon(QIcon(pixmap))

    def set_label(self, label: str) -> None:
        self.setAccessibleName(label)
        self.setToolTip(label)

    def set_icon(self, icon_name: str) -> None:
        self.icon_name = icon_name
        self.refresh_icon()


__all__ = ["IconButton"]
