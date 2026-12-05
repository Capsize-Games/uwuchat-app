"""Native title, avatar, and system-tray controls."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QIcon, QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QMenu, QSystemTrayIcon, QVBoxLayout,
    QWidget,
)

from .icon_button import IconButton
from .resources import package_file


def app_icon() -> QIcon:
    """Load the packaged UwUchat ghost for native OS surfaces."""
    return QIcon(str(package_file("uwuchat-ghost.png")))


def ghost_pixmap(size: int) -> QPixmap:
    """Return a scaled avatar for native sign-in and chat headers."""
    image = QPixmap(str(package_file("uwuchat-ghost.png")))
    return image.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation)


def setup_window(window) -> None:
    """Create the compact native shell around the app's view stack."""
    window.setWindowTitle("UwUchat")
    window.setWindowIcon(app_icon())
    window.resize(520, 780)
    window.setMinimumSize(420, 560)
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 8, 0, 12)
    layout.addWidget(_header_widget(window))
    layout.addWidget(_pages_widget(window), 1)
    window.setCentralWidget(body)


def _pages_widget(window) -> QWidget:
    """Pad page content while the header border spans edge to edge."""
    holder = QWidget()
    holder_layout = QVBoxLayout(holder)
    holder_layout.setContentsMargins(4, 0, 4, 0)
    holder_layout.addWidget(window.pages)
    return holder


def _header_widget(window) -> QWidget:
    """Wrap the title row so the theme draws its bottom border."""
    holder = QWidget()
    holder.setObjectName("chatHeader")
    row = _header(window)
    row.setContentsMargins(12, 0, 12, 6)
    holder.setLayout(row)
    return holder


def _header(window) -> QHBoxLayout:
    row = QHBoxLayout()
    _add_identity(window, row)
    _add_controls(window, row)
    return row


def _add_identity(window, row: QHBoxLayout) -> None:
    avatar = QLabel()
    avatar.setPixmap(ghost_pixmap(40))
    window.header_character = QLabel("UwUchat")
    window.header_character.setObjectName("pageTitle")
    window.header_mood = QLabel("")
    window.header_mood.setObjectName("mutedText")
    row.addWidget(avatar)
    row.addWidget(window.header_character)
    row.addWidget(window.header_mood, 1)


def _add_controls(window, row: QHBoxLayout) -> None:
    window.characters_button = IconButton(
        "users", "Choose a character", compact=True)
    window.settings_button = IconButton(
        "settings", "Account and settings", compact=True)
    window.menu_button = IconButton("menu", "More options", compact=True)
    window.characters_button.clicked.connect(window._show_characters)
    window.settings_button.clicked.connect(window._open_account_settings)
    window.menu_button.clicked.connect(lambda: _show_menu(window))
    _build_menu(window)
    for button in (window.characters_button, window.settings_button, window.menu_button):
        row.addWidget(button)


def _build_menu(window) -> None:
    window.menu = QMenu(window)
    window.topmost_action = QAction("Keep on top", window.menu)
    window.topmost_action.setCheckable(True)
    window.topmost_action.setToolTip("The desktop environment may ignore this request.")
    window.topmost_action.toggled.connect(window._set_topmost)
    window.menu.addAction(window.topmost_action)
    window.menu.addAction("Refresh conversation", window._refresh_history)
    window.menu.addSeparator()
    window.menu.addAction("Sign out", window._sign_out)
    window.menu.addSeparator()
    window.menu.addAction("Quit", window._quit)


def _show_menu(window) -> None:
    window.menu.exec(window.menu_button.mapToGlobal(window.menu_button.rect().bottomLeft()))


def make_tray(window) -> QSystemTrayIcon:
    """Create standard show, web, and quit system-tray actions."""
    tray = QSystemTrayIcon(app_icon(), window)
    menu = QMenu()
    _add_tray_actions(window, menu)
    tray.setContextMenu(menu)
    tray.activated.connect(window._tray_activated)
    if QSystemTrayIcon.isSystemTrayAvailable():
        tray.show()
    return tray


def _add_tray_actions(window, menu: QMenu) -> None:
    show = QAction("Show UwUchat", menu)
    show.triggered.connect(window.show_chat)
    menu.addAction(show)
    menu.addSeparator()
    quit_action = QAction("Quit", menu)
    quit_action.triggered.connect(window._quit)
    menu.addAction(quit_action)
