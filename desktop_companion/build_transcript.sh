#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
CLIENT="$ROOT/../client/node_modules/.bin/vite"
DEST="$ROOT/src/uwuchat_companion/transcript"
cd "$ROOT/transcript"
"$CLIENT" build --config vite.config.mjs
rm -rf "$DEST"
mkdir -p "$DEST"
cp -R dist/. "$DEST/"
mkdir -p "$DEST/licenses"
NOTICE="$ROOT/src/uwuchat_companion/TRANSCRIPT_THIRD_PARTY_NOTICES.txt"
: > "$NOTICE"
for package in react react-dom react-markdown remark-gfm remark-math rehype-katex rehype-highlight katex highlight.js lucide-react; do
  PACKAGE_DIR="$ROOT/../../../client/node_modules/$package"
  LICENSE=$(find "$PACKAGE_DIR" -maxdepth 1 -type f \
    \( -iname 'license' -o -iname 'license.txt' -o -iname 'license.md' \) -print -quit)
  VERSION=$(node -p "require('$PACKAGE_DIR/package.json').version")
  TYPE=$(node -p "require('$PACKAGE_DIR/package.json').license")
  printf '%s %s — %s\n' "$package" "$VERSION" "$TYPE" >> "$NOTICE"
  if [ -n "$LICENSE" ]; then
    cp "$LICENSE" "$DEST/licenses/$package-$(basename "$LICENSE")"
  fi
done
