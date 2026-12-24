#!/usr/bin/env bash
# Build a Linux x86_64 AppImage from Nuitka standalone output.
# Usage: bash tools/build_linux_appimage.sh [output-path]
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$HERE/.." && pwd)"
DIST_DIR="$PROJECT_DIR/dist"
OUT_PATH="${1:-$DIST_DIR/CelSuite-v2612.24.0-Linux-x86_64.AppImage}"

DIST_ROOT=""
for d in "$DIST_DIR"/*.dist; do
  if [[ -d "$d" ]] && find "$d" -maxdepth 1 -type f -perm -u+x | grep -q .; then
    DIST_ROOT="$d"
    break
  fi
done
if [[ -z "$DIST_ROOT" ]]; then
  echo "No Nuitka standalone .dist folder found in $DIST_DIR" >&2
  exit 1
fi
if [[ -x "$DIST_ROOT/CelSuite" ]]; then
  BIN_NAME="CelSuite"
else
  BIN_PATH="$(find "$DIST_ROOT" -maxdepth 1 -type f -perm -u+x ! -name '*.so*' | head -n 1)"
  BIN_NAME="$(basename "$BIN_PATH")"
fi

WORK="$(mktemp -d /tmp/celsuite-appimage.XXXXXX)"
APPDIR="$WORK/CelSuite.AppDir"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/lib" "$APPDIR/usr/share/icons/hicolor/512x512/apps" "$APPDIR/usr/share/applications"
cp -a "$DIST_ROOT"/. "$APPDIR/usr/bin/"

# Icon (512x512 PNG generated from assets/icon.png)
cp "$PROJECT_DIR/assets/icon.png" "$APPDIR/celsuite.png"
cp "$APPDIR/celsuite.png" "$APPDIR/.DirIcon"
cp "$APPDIR/celsuite.png" "$APPDIR/usr/share/icons/hicolor/512x512/apps/celsuite.png"

cat > "$APPDIR/AppRun" <<'SH'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
export LD_LIBRARY_PATH="$HERE/usr/lib:$HERE/usr/bin${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export QTWEBENGINE_DISABLE_SANDBOX=1
exec "$HERE/usr/bin/__BIN_NAME__" "$@"
SH
sed -i "s/__BIN_NAME__/${BIN_NAME}/g" "$APPDIR/AppRun"
chmod +x "$APPDIR/AppRun"

cat > "$APPDIR/celsuite.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=CelSuite
Comment=The CelSuite mini-website as a native desktop app
Exec=__BIN_NAME__
Icon=celsuite
Terminal=false
Categories=Network;WebBrowser;Utility;
StartupWMClass=CelSuite
EOF
sed -i "s/__BIN_NAME__/${BIN_NAME}/g" "$APPDIR/celpiano.desktop"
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
