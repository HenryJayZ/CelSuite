#!/usr/bin/env python3
"""Prunes Nuitka standalone output by removing unused Qt plugins, metadata and docs.

Adapted from CelSuite Arqua tools/prune_dist.py. CelSuite PC keeps Qt6Svg,
Qt6DBus and QtWebEngine (the app is a WebEngine shell).
"""

from __future__ import annotations

import shutil
from pathlib import Path

UNUSED_IMAGE_PLUGINS = {
    "libqpdf.so", "libqtiff.so", "libqicns.so", "libqtga.so", "libqwbmp.so", "libqgif.so",
    "qpdf.dll", "qtiff.dll", "qicns.dll", "qtga.dll", "qwbmp.dll", "qgif.dll",
}
UNUSED_PLATFORM_PLUGINS = {
    "libqeglfs.so", "libqlinuxfb.so", "libqminimalegl.so", "libqvnc.so", "libqvkkhrdisplay.so",
    "qegldeviceintegration.dll", "qminimalegl.dll", "qvnc.dll", "qdirect2d.dll",
    "libqwayland-egl.so",
}
REMOVE_PATTERNS = (
    "**/translations", "**/qml", "**/resources", "**/include", "**/mkspecs",
    "**/Qt6Quick*", "**/Qt6Qml*", "**/Qt6Designer*", "**/Qt6Pdf*",
    "**/Qt6Sql*", "**/Qt6Test*", "**/Qt6Xml*", "**/Qt6OpenGL*", "**/Qt6Charts*",
    "**/Qt6Graphs*", "**/Qt6DataVisualization*", "**/Qt6SpatialAudio*", "**/Qt6TextToSpeech*",
    "**/Qt6Bluetooth*", "**/Qt6Nfc*", "**/Qt6Positioning*", "**/Qt6Sensors*", "**/Qt6SerialPort*",
    "**/Qt6WebSockets*", "**/Qt6WebChannel*", "**/Qt6ShaderTools*", "**/Qt6Help*", "**/Qt6UiTools*",
    "**/Qt6PrintSupport*", "**/Qt6Multimedia*",
    "**/*.pyi", "**/*.py", "**/*.h", "**/*.a", "**/*.lib", "**/*.pdb",
    "**/__pycache__", "**/.libs", "**/*.dist-info", "**/tests", "**/test",
)
KEEP_LIBS = {
    "Qt6Core", "Qt6Gui", "Qt6Widgets", "Qt6Network", "Qt6Svg", "Qt6DBus",
    "Qt6WebEngineCore", "Qt6WebEngineWidgets", "Qt6WebEngineQuick",
    "Qt6XcbQpa", "Qt6WaylandClient", "Qt6WaylandEglClientHwIntegration", "Qt6WlShellIntegration",
}


def prune(root: Path, remove_embedded_python: bool = True) -> dict[str, int]:
    root = Path(root)
    removed_bytes = 0
    removed_files = 0
    if not root.exists():
        return {"files": 0, "bytes": 0}
    for p in list(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix().lower()
        name = p.name
        drop = False
        if "/imageformats/" in rel and name in UNUSED_IMAGE_PLUGINS:
            drop = True
        if "/platforms/" in rel and name in UNUSED_PLATFORM_PLUGINS:
            drop = True
        if ("/qml" in rel or "/translations/" in rel or "/resources/" in rel) and p.suffix.lower() in (".qml", ".pak", ".dat", ".qm", ".js", ".mjs"):
            drop = True
        if drop:
            try:
                removed_bytes += p.stat().st_size
                p.unlink()
                removed_files += 1
            except OSError:
                pass
    for pat in REMOVE_PATTERNS:
        for p in list(root.glob(pat)):
            if not p.exists():
                continue
            if p.is_dir():
                size = sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
                count = sum(1 for f in p.rglob("*") if f.is_file())
                shutil.rmtree(p, ignore_errors=True)
                removed_bytes += size
                removed_files += count
            elif p.is_file():
                try:
                    removed_bytes += p.stat().st_size
                    p.unlink()
                    removed_files += 1
                except OSError:
                    pass
    for p in list(root.rglob("*")):
        if p.is_file():
            name = p.name
            if name.startswith("libQt6") and ".so" in name:
                base = name.split(".so")[0]
                module_base = base[3:] if base.startswith("lib") else base
                if module_base not in KEEP_LIBS:
                    try:
                        removed_bytes += p.stat().st_size
                        p.unlink()
                        removed_files += 1
                    except OSError:
                        pass
    if remove_embedded_python:
        for p in list(root.glob("**/libpython*")):
            if p.is_file() and p.suffix in (".a", ".py", ".pyc", ".pyi"):
                try:
                    removed_bytes += p.stat().st_size
                    p.unlink()
                    removed_files += 1
                except OSError:
                    pass
    return {"files": removed_files, "bytes": removed_bytes}


if __name__ == "__main__":
    import sys
    targets = sys.argv[1:] or [str(p) for p in Path("dist").glob("*.dist")]
    for t in targets:
        info = prune(Path(t))
        print(f"Pruned {t}: removed {info['files']} files ({info['bytes'] / 1048576:.1f} MB)")
