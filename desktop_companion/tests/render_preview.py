"""Render a synthetic, non-account transcript for local visual review."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from uwuchat_companion.window import CompanionWindow
from uwuchat_companion.theme import apply_theme


def _wait_for_page(view, window, output: Path) -> None:
    loop = QEventLoop()
    deadline = QTimer()
    deadline.setSingleShot(True)
    deadline.timeout.connect(loop.quit)
    deadline.start(10000)
    _poll(view, window, output, loop)
    loop.exec()


def _poll(view, window, output: Path, loop: QEventLoop) -> None:
    view.transcript.page().runJavaScript(
        "Boolean(window.renderTranscript)",
        lambda ready: _rendered(ready, view, window, output, loop),
    )


def _rendered(ready, view, window, output: Path, loop: QEventLoop) -> None:
    if ready:
        view.set_history(_fixture())
        QTimer.singleShot(1800, lambda: _save(window, output, loop))
    else:
        QTimer.singleShot(100, lambda: _poll(view, window, output, loop))


def _fixture() -> dict:
    return {"messages": [
        {"role": "assistant", "content": "Hey! What are you working on today?"},
        {"role": "user", "content": "I'm planning a small Python script to sort a folder of photos."},
        {"role": "assistant", "content": "You can read each photo's date from its metadata, then sort the file paths by that value."},
        {"role": "user", "content": "Could you help sketch out the first version?"},
        {"role": "assistant", "content": "Sure. Use `pathlib` to list the files, read each date, and sort the results. Print the sorted names first so you can check the order before moving anything."},
        {"role": "user", "content": "That gives me a place to start, thanks."},
        {"role": "assistant", "content": "You're welcome. If you have a sample photo or metadata format, we can work through that next."},
    ], "current_mood": {"mood": "curious", "emoji": "✦"}}


def _save(window: CompanionWindow, output: Path, loop: QEventLoop) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    if window.grab().save(str(output)):
        print(f"Saved synthetic transcript preview: {output}")
    else:
        print("Could not save preview", file=sys.stderr)
    loop.quit()


def main() -> None:
    output = Path(sys.argv[1])
    app = QApplication([])
    apply_theme(app, "UwU")
    temporary = tempfile.TemporaryDirectory()
    with patch("uwuchat_companion.window.configure"), patch.object(CompanionWindow, "_start"):
        window = CompanionWindow("http://127.0.0.1:5173", "http://127.0.0.1:8080",
                                 Path(temporary.name), theme_name="UwU")
    window.chat_view.set_character("UwU")
    window.chat_view.set_history(_fixture())
    window.pages.setCurrentWidget(window.chat_view)
    window.header_character.setText("UwU")
    window.show()
    QTimer.singleShot(50, lambda: _wait_for_page(window.chat_view, window, output))
    QTimer.singleShot(12000, app.quit)
    app.exec()
    window._tray.hide()
    window._bubble.close()
    temporary.cleanup()


if __name__ == "__main__":
    main()
