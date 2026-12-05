"""Words and small scripts the bundle builder writes out.

Everything a person may read in the finished bundle lives
here, in plain words: the launcher, the smoke check, the
updates note, and ``START-HERE.html``. Keeping the text in
one small module keeps the builder about copying files,
and lets the tests read the exact words that will ship.
"""

from __future__ import annotations

from string import Template

from projects.uwuchat.local_node.config import (
    DEFAULT_PORT,
    LOOPBACK_HOST,
)
from projects.uwuchat.local_node.packaging_layout import (
    LAUNCHER_NAME,
)

WRONG_PYTHON_SENTENCE = (
    "UwUChat needs Python 3.13 on this computer, so please "
    "add Python 3.13 and start UwUChat again."
)
LAUNCHER_TEXT = """#!/bin/sh
set -eu
BUNDLE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PY="$BUNDLE/venv/bin/python"
[ -x "$PY" ] || PY=$(command -v python3 || true)
PY_VER=""
PY_CHECK='import sys;v=sys.version_info;print(v[0],v[1],sep=".")'
if [ -n "$PY" ]; then
    PY_VER=$("$PY" -c "$PY_CHECK" 2>/dev/null || true)
fi
if [ "$PY_VER" != "3.13" ]; then
    echo "UwUChat needs Python 3.13 on this computer, so" \\
        "please add Python 3.13 and start UwUChat again." >&2
    exit 1
fi
PYTHONPATH="$BUNDLE/app/server/src:$BUNDLE/app"
export PYTHONPATH PYTHONNOUSERSITE=1
exec "$PY" -m projects.uwuchat.local_node \\
    --static-dir "$BUNDLE/app/projects/uwuchat/client/dist" "$@"
"""
FROZEN_LAUNCHER_TEXT = """#!/bin/sh
set -eu
case $0 in
*/*) BUNDLE_DIR=${0%/*} ;;
*) BUNDLE_DIR=. ;;
esac
BUNDLE=$(CDPATH= cd -- "$BUNDLE_DIR" && pwd)
PY="$BUNDLE/python/bin/python3.13"
if [ ! -x "$PY" ]; then
    echo "UwUChat could not find its own Python 3.13" \\
        "inside this folder." >&2
    exit 1
fi
PYTHONPATH="$BUNDLE/app/server/src:$BUNDLE/app"
export PYTHONPATH PYTHONNOUSERSITE=1
exec "$PY" -m projects.uwuchat.local_node \\
    --static-dir "$BUNDLE/app/projects/uwuchat/client/dist" "$@"
"""
SMOKE_TEXT = """#!/bin/sh
set -eu
BUNDLE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PORT="${1:-18188}"
DATA=$(mktemp -d)
"$BUNDLE/uwuchat-node" --data-dir "$DATA" --port "$PORT" \\
    --no-browser &
NODE_PID=$!
trap 'kill $NODE_PID 2>/dev/null || true' EXIT
for _ in $(seq 1 60); do
    if curl -fs "http://127.0.0.1:$PORT/health" >/dev/null; then
        echo "SMOKE PASS http://127.0.0.1:$PORT/health"
        exit 0
    fi
    sleep 1
done
echo "SMOKE FAIL: node did not answer /health" >&2
exit 1
"""
UPDATES_TEXT = """# Getting a newer version

UwUChat does not update itself. Automatic updates are
disabled in this build, and nothing is downloaded in the
background.

To move to a newer version, get the newer version from
the same place you got this copy. Then stop this copy:
click the UwUChat window, hold Ctrl, and press C. When
it says UwUChat has stopped, close the window, and
start the new copy in its place. That is the whole
update.

Your chats are not inside this folder, so replacing it
does not delete them. They are kept in your UwUChat
data folder (~/.local/share/uwuchat/data on Linux),
unless you chose a different folder when starting
UwUChat. The newer version reads the same folder, so
your chats and your sign-in stay as they were.

Before you switch, you can save an extra copy: open
Settings, choose "Your data", and choose "Back up my
data". Keep that backup file somewhere safe, like a
password.
"""
_START_HERE = Template("""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Start UwUChat here</title>
</head>
<body>
<h1>Start UwUChat here</h1>
<ol>
<li>Double-click <strong>$launcher</strong> in this folder.
If double-clicking does nothing, open a terminal in this
folder, type <strong>./$launcher</strong>, and press Enter.</li>
<li>A window opens and stays open. After a short wait, it
says UwUChat is ready, and your web browser opens by
itself. Keep that window open while you chat.</li>
<li>If your browser does not open, copy this address into
it: <a href="$url">$url</a></li>
</ol>
<p>If that address is busy, UwUChat picks the next free
address instead. The window always shows the address to
use.</p>
<h2>Where your chats live</h2>
<p>Your chats are saved in your home folder, inside
<strong>.local/share/uwuchat/data</strong>. The window also
shows this folder when UwUChat starts. It sits outside
this folder, so a newer copy of UwUChat keeps your chats.
A note of each start is kept in <strong>logs/node.log</strong>
inside that same folder.</p>
<h2>How to stop</h2>
<p>Click the UwUChat window, then hold <strong>Ctrl</strong>
and press <strong>C</strong>. When it says UwUChat has
stopped, you can close the window.</p>
$python_section
</body>
</html>
""")


_HOST_PYTHON_SECTION = """<h2>About Python 3.13</h2>
<p>UwUChat runs with the help of a tool called Python,
version 3.13. When UwUChat starts, it checks the version
first. If it finds a different version, it stops and tells
you in one plain sentence instead of showing confusing
error text, so you can add Python 3.13 and try again.</p>"""
_FROZEN_PYTHON_SECTION = """<h2>About Python</h2>
<p>This copy of UwUChat carries its own Python 3.13
inside this folder. There is nothing extra to add to
this computer before you start UwUChat.</p>"""


def start_here_html(frozen: bool = False) -> str:
    """Return the bundle's ``START-HERE.html`` page."""
    url = f"http://{LOOPBACK_HOST}:{DEFAULT_PORT}/"
    section = _FROZEN_PYTHON_SECTION if frozen \
        else _HOST_PYTHON_SECTION
    return _START_HERE.substitute(
        launcher=LAUNCHER_NAME, url=url, python_section=section
    )


__all__ = [
    "FROZEN_LAUNCHER_TEXT",
    "LAUNCHER_TEXT",
    "SMOKE_TEXT",
    "UPDATES_TEXT",
    "WRONG_PYTHON_SENTENCE",
    "start_here_html",
]
