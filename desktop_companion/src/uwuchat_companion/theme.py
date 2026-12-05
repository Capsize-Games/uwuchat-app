"""Native palette tokens copied from UwUchat's client theme stylesheet."""

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from .icon_button import IconButton

THEMES = {
    "UwU": "uwu", "Light": "light", "Mint": "mint",
    "Neon": "neon", "System": "system",
}
_TOKENS = {
    "uwu": {
        "bg": "#16162a", "chrome": "#232340", "panel": "#1c1c30",
        "text": "#c8c8c8", "secondary": "#a0a0a8", "heading": "#e0e0e0",
        "border": "#333333", "primary": "#0084b9", "input": "#0e0e1c",
    },
    "mint": {
        "bg": "#183c32", "chrome": "#1e5c44", "panel": "#2e8c6a",
        "text": "#e0f5eb", "secondary": "#aaf0d1", "heading": "#ffffff",
        "border": "#2e8c6a", "primary": "#3eb489", "input": "#183c32",
    },
    "neon": {
        "bg": "#0f0f0f", "chrome": "#1a1a1a", "panel": "#222222",
        "text": "#ffffff", "secondary": "#39ff14", "heading": "#00fff7",
        "border": "#393e46", "primary": "#39ff14", "input": "#0f0f0f",
    },
    "light": {
        "bg": "#f0f0f0", "chrome": "#ffffff", "panel": "#ffffff",
        "text": "#000000", "secondary": "#1a1a1a", "heading": "#000000",
        "border": "#b0b0b0", "primary": "#007acc", "input": "#e9e9ef",
    },
}
_SHARED_STYLESHEET = """
    QWidget {{ color: {text}; font-size: 13px; }}
    QMainWindow, QDialog {{ background: {bg}; }}
    QWidget#chatHeader {{ border-bottom: 1px solid {border}; }}
    QLabel#pageTitle {{ color: {heading}; font-size: 16px; font-weight: 600; }}
    QLabel#sectionTitle {{
      color: {heading}; font-size: 16px; font-weight: 600;
    }}
    QLabel#mutedText {{ color: {muted}; }}
    QLineEdit, QPlainTextEdit, QListWidget, QComboBox {{
      background: {input}; color: {text}; border: 1px solid {border};
      border-radius: 0; padding: 8px;
      selection-background-color: {primary};
    }}
    QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{
      border: 1px solid {primary};
    }}
    QPushButton:focus, QToolButton:focus {{ border-color: {primary}; }}
    QPushButton {{
      background: {chrome}; color: {heading}; border: 1px solid {border};
      border-radius: 0; padding: 9px 12px; min-height: 24px;
    }}
    QPushButton:hover, QToolButton:hover {{
      background: {panel}; border-color: {primary};
    }}
    QPushButton:pressed {{ background: {input}; }}
    QPushButton:disabled {{ color: {muted}; background: {bg}; }}
    QPushButton#primaryButton {{
      background: {primary}; color: {heading}; border-color: {primary};
      font-weight: 600;
    }}
    QToolButton {{ background: transparent; border: 1px solid transparent;
      border-radius: 0; padding: 6px; }}
    QGroupBox {{
      border: 1px solid {border}; border-radius: 0;
      margin-top: 10px; padding: 12px 10px 10px;
      font-weight: 600;
    }}
    QGroupBox::title {{
      subcontrol-origin: margin; left: 12px; padding: 0 5px;
    }}
    QTabWidget::pane {{
      border: 1px solid {border}; border-radius: 0; top: -1px;
    }}
    QTabBar::tab {{
      background: transparent; color: {muted}; padding: 8px 14px;
      border-bottom: 2px solid transparent;
    }}
    QTabBar::tab:selected {{
      color: {heading}; border-bottom-color: {primary};
    }}
    QTabBar::tab:hover {{ color: {heading}; }}
    QFrame#characterCard {{
      background: {panel}; border: 1px solid {border}; border-radius: 0;
    }}
    QFrame#characterCard[selected="true"] {{
      background: {chrome}; border-color: {primary};
    }}
    QListWidget#characterList {{
      background: transparent; border: none; padding: 0;
    }}
    QListWidget#characterList::item {{
      background: transparent; border: none;
    }}
    QListWidget#characterList::item:selected {{
      background: transparent; border: none;
    }}
    QLabel#characterAvatar {{
      background: {chrome}; color: {primary}; border-radius: 18px;
      font-size: 14px; font-weight: 700;
    }}
    QLabel#characterName {{ color: {heading}; font-weight: 600; }}
    QFrame#loginCard {{
      background: {panel}; border: 1px solid {border}; border-radius: 0;
    }}
    QScrollBar:vertical {{
      background: transparent; width: 10px; margin: 0;
    }}
    QScrollBar::handle:vertical {{
      background: {border}; border-radius: 0; min-height: 24px;
    }}
    QScrollBar::handle:vertical:hover {{ background: {muted}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
      height: 0; border: none;
    }}
    QScrollArea {{ background: {bg}; border: none; }}
    QMenu {{
      background: {chrome}; color: {text}; border: 1px solid {border};
    }}
    QMenu::item:selected {{ background: {panel}; }}
    """


def apply_theme(app: QApplication, name: str) -> None:
    """Set a project theme or restore the platform's standard palette."""
    theme = THEMES.get(name, "uwu")
    if theme == "system":
        app.setPalette(app.style().standardPalette())
        app.setStyleSheet(_system_stylesheet())
        _refresh_icons(app)
        return
    values = _TOKENS[theme]
    palette = _palette(values)
    app.setPalette(palette)
    app.setStyleSheet(_stylesheet(values))
    _refresh_icons(app)


def _palette(values: dict[str, str]) -> QPalette:
    palette = QPalette()
    _set_palette_colors(palette, values)
    return palette


def _set_palette_colors(palette: QPalette, values: dict[str, str]) -> None:
    for role, token in _palette_roles().items():
        palette.setColor(role, QColor(values[token]))


def _palette_roles() -> dict[QPalette.ColorRole, str]:
    return {
        QPalette.ColorRole.Window: "bg",
        QPalette.ColorRole.WindowText: "text",
        QPalette.ColorRole.Base: "input",
        QPalette.ColorRole.AlternateBase: "panel",
        QPalette.ColorRole.ToolTipBase: "chrome",
        QPalette.ColorRole.ToolTipText: "text",
        QPalette.ColorRole.Text: "text",
        QPalette.ColorRole.Button: "chrome",
        QPalette.ColorRole.ButtonText: "heading",
        QPalette.ColorRole.BrightText: "primary",
        QPalette.ColorRole.Link: "primary",
        QPalette.ColorRole.Highlight: "primary",
        QPalette.ColorRole.HighlightedText: "heading",
        QPalette.ColorRole.Mid: "border",
        QPalette.ColorRole.PlaceholderText: "secondary",
    }


def _stylesheet(values: dict[str, str]) -> str:
    return _shared_stylesheet().format(
        bg=values["bg"], chrome=values["chrome"], panel=values["panel"],
        text=values["text"], muted=values["secondary"],
        heading=values["heading"], border=values["border"],
        primary=values["primary"], input=values["input"],
    )


def _system_stylesheet() -> str:
    return _shared_stylesheet().format(
        bg="palette(window)", chrome="palette(button)",
        panel="palette(alternate-base)",
        text="palette(window-text)", muted="palette(placeholder-text)",
        heading="palette(button-text)", border="palette(mid)",
        primary="palette(highlight)", input="palette(base)",
    )


def transcript_colors(name: str) -> dict[str, str]:
    """Return tokens for the offline renderer for the selected theme."""
    key = THEMES.get(name, "uwu")
    if key == "system":
        palette = QApplication.palette()
        values = {
            "bg": palette.color(QPalette.ColorRole.Window).name(),
            "chrome": palette.color(QPalette.ColorRole.Button).name(),
            "panel": palette.color(QPalette.ColorRole.AlternateBase).name(),
            "text": palette.color(QPalette.ColorRole.WindowText).name(),
            "secondary": palette.color(
                QPalette.ColorRole.PlaceholderText
            ).name(),
            "primary": palette.color(QPalette.ColorRole.Highlight).name(),
            "input": palette.color(QPalette.ColorRole.Base).name(),
            "border": palette.color(QPalette.ColorRole.Mid).name(),
        }
        return _transcript_tokens(values)
    return _transcript_tokens(_TOKENS[key])


def _transcript_tokens(values: dict[str, str]) -> dict[str, str]:
    return {
        "text": values["text"], "muted": values["secondary"],
        "panel": values["panel"], "chrome": values["chrome"],
        "primary": values["primary"], "input": values["input"],
        "border": values["border"],
    }


def _shared_stylesheet() -> str:
    return _SHARED_STYLESHEET


def _refresh_icons(app: QApplication) -> None:
    for widget in app.allWidgets():
        if isinstance(widget, IconButton):
            widget.refresh_icon()


__all__ = ["THEMES", "apply_theme", "transcript_colors"]
