#!/bin/sh
# /usr/bin/uwuchat: explicit origins win, otherwise validated loopback.
set -e
QTROOT=/opt/uwuchat/_internal/PySide6/Qt
export QTWEBENGINEPROCESS_PATH="$QTROOT/libexec/QtWebEngineProcess"
export QTWEBENGINE_RESOURCES_PATH="$QTROOT/resources"
export QTWEBENGINE_LOCALES_PATH="$QTROOT/translations/qtwebengine_locales"
BIN=/opt/uwuchat/uwuchat
ORIGIN="${UWUCHAT_ORIGIN:-http://127.0.0.1:8188}"
if [ -n "$UWUCHAT_API_ORIGIN" ]; then
  exec "$BIN" --origin "$ORIGIN" --api-origin "$UWUCHAT_API_ORIGIN" "$@"
fi
exec "$BIN" --origin "$ORIGIN" "$@"
