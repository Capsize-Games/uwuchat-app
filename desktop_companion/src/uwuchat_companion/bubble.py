"""Small floating launcher for the existing companion chat window."""

from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QPushButton

from .resources import package_file


class CompanionBubble(QPushButton):
    """Show the UwU launcher without occupying a full chat window."""

    activated = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("UwU launcher")
        flags = Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(72, 72)
        self.setStyleSheet("QPushButton { background: transparent; border: 0; }")
        self.setIcon(QIcon(str(package_file("uwuchat-ghost.png"))))
        self.setIconSize(QSize(68, 68))
        self.setToolTip("Open UwUchat")
        self.setAccessibleName("Open UwU chat")
        self.clicked.connect(self.activated)
        self._drag_start = None
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.right() - 88, screen.bottom() - 88)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_start = (event.globalPosition().toPoint(), self.pos())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_start and event.buttons() & Qt.LeftButton:
            start, position = self._drag_start
            self.move(position + event.globalPosition().toPoint() - start)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        moved = self._drag_start and (self.pos() - self._drag_start[1])
        self._drag_start = None
        if moved and moved.manhattanLength() > 5:
            self.setDown(False)
            event.accept()
            return
        super().mouseReleaseEvent(event)
