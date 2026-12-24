#!/usr/bin/env bash
# Build a Linux x86_64 AppImage from the Rust release binary.
# Usage: bash tools/build_linux_appimage.sh [output-path]
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$HERE/.." && pwd)"
OUT_PATH="${1:-$PROJECT_DIR/dist/CelSuite-v2612.24.0-Linux-x86_64.AppImage}"
BIN_PATH="${CELSUITE_BIN:-$PROJECT_DIR/target/release/celsuite}"

if [[ ! -x "$BIN_PATH" ]]; then
  echo "Rust binary not found at $BIN_PATH (run cargo build --release first)" >&2
  exit 1
fi
BIN_NAME="$(basename "$BIN_PATH")"

WORK="$(mktemp -d /tmp/celsuite-appimage.XXXXXX)"
APPDIR="$WORK/CelSuite.AppDir"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/icons/hicolor/512x512/apps" "$APPDIR/usr/share/applications"
cp -a "$BIN_PATH" "$APPDIR/usr/bin/$BIN_NAME"

cp "$PROJECT_DIR/assets/icon.png" "$APPDIR/celsuite.png"
cp "$APPDIR/celsuite.png" "$APPDIR/.DirIcon"
cp "$APPDIR/celsuite.png" "$APPDIR/usr/share/icons/hicolor/512x512/apps/celsuite.png"

printf '#!/bin/sh\nHERE="$(dirname "$(readlink -f "$0")")"\nexport WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1\nexec "$HERE/usr/bin/%s" "$@"\n' "$BIN_NAME" > "$APPDIR/AppRun"
chmod +x "$APPDIR/AppRun"

printf '[Desktop Entry]\nType=Application\nName=CelSuite\nComment=The CelSuite mini-website as a native desktop app\nExec=%s\nIcon=celsuite\nTerminal=false\nCategories=Network;WebBrowser;Utility;\nStartupWMClass=CelSuite\n' "$BIN_NAME" > "$APPDIR/celsuite.desktop"
cp "$APPDIR/celsuite.desktop" "$APPDIR/usr/share/applications/celsuite.desktop"

TOOLS_DIR="${CELSUITE_APPIMAGE_TOOLS:-/tmp/opencode/appimagetool}"
mkdir -p "$TOOLS_DIR"
TOOL="$TOOLS_DIR/appimagetool-x86_64.AppImage"
if [[ ! -x "$TOOL" && ! -d "$TOOLS_DIR/squashfs-root" ]]; then
  echo "Downloading appimagetool..."
  curl -fsSL --retry 3 -o "$TOOL" \
    https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$TOOL"
fi
if [[ ! -d "$TOOLS_DIR/squashfs-root" ]]; then
  (cd "$TOOLS_DIR" && "$TOOL" --appimage-extract >/dev/null)
fi
mkdir -p "$(dirname "$OUT_PATH")"
ARCH=x86_64 "$TOOLS_DIR/squashfs-root/AppRun" --no-appstream "$APPDIR" "$OUT_PATH"
chmod +x "$OUT_PATH"
echo "APPIMAGE_READY $OUT_PATH $(stat -c%s "$OUT_PATH") bytes"
