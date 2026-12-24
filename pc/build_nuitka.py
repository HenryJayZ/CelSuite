#!/usr/bin/env python3
"""Build CelSuite PC with Nuitka.

Mirrors the CelSuite Arqua/Cellium PC packaging: PySide6 plugin, pruned Qt
plugins/translations, -OO, --deployment, nofollow import pruning.
Linux: --target standalone (feeds tools/build_linux_appimage.sh).
Windows: --target onefile --upx (single portable exe).

"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
DIST_DIR = PROJECT_DIR / "dist"
APP_NAME = "CelSuite"
APP_VERSION = "2612.24.0"
ENTRY = PROJECT_DIR / "nuitka_entry.py"

NO_FOLLOW = [
    "tkinter", "xmlrpc", "ftplib", "imaplib", "poplib", "smtplib",
    "pydoc", "lib2to3", "test", "distutils", "unittest", "pytest",
]


def build(target: str = "standalone", use_upx: bool = False, jobs: int | None = None) -> Path:
    fonts = sorted((PROJECT_DIR / "assets" / "soundfonts").glob("*.sf*"))
    if not fonts and not os.environ.get("CELPIANO_ALLOW_NO_SOUNDFONTS"):
        raise SystemExit(
            "No SoundFonts found in assets/soundfonts/ — run "
            "`python scripts/fetch_soundfonts.py all` first "
            "(or set CELPIANO_ALLOW_NO_SOUNDFONTS=1 to build without them)."
        )
    print(f"Embedding SoundFonts: {[f.name for f in fonts]}", flush=True)
    cmd = [
        sys.executable, "-m", "nuitka", f"--{target}",
        "--enable-plugin=pyside6",
        "--include-qt-plugins=sensible,imageformats,iconengines",
        "--noinclude-qt-translations",
        "--noinclude-unittest-mode=nofollow",
        "--noinclude-setuptools-mode=nofollow",
        "--python-flag=-OO",
        "--deployment",
        "--assume-yes-for-downloads",
        "--remove-output",
        f"--output-dir={DIST_DIR}",
        f"--output-filename={APP_NAME}",
        "--include-module=main",
        f"--include-data-files={PROJECT_DIR / 'assets' / 'icon.png'}=assets/icon.png",
    ]
    for mod in NO_FOLLOW:
        cmd.append(f"--nofollow-import-to={mod}")

    if os.name == "nt":
        cmd += [
            "--windows-console-mode=disable",
            f"--windows-icon-from-ico={PROJECT_DIR / 'assets' / 'icon.ico'}",
            "--msvc=latest",
            f"--product-name={APP_NAME}",
            "--company-name=HenryJayZ",
            f"--file-version={APP_VERSION}",
            f"--product-version={APP_VERSION}",
            "--copyright=HenryJayZ",
        ]
        if use_upx and shutil.which("upx"):
            cmd.append("--enable-plugin=upx")
            if target == "onefile":
                cmd.append("--onefile-no-compression")
        if target == "onefile":
            cmd += [
                "--onefile-tempdir-spec={CACHE_DIR}/HenryJayZ/CelSuite/{VERSION}",
                "--onefile-cache-mode=cached",
            ]

    n_jobs = jobs or max(1, min(16, os.cpu_count() or 4))
    if n_jobs > 1:
        cmd.append(f"--jobs={n_jobs}")

    cmd.append(str(ENTRY))
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, cwd=PROJECT_DIR)
    return DIST_DIR


def main() -> int:
    ap = argparse.ArgumentParser(description="Build CelPiano with Nuitka")
    ap.add_argument("--target", choices=["standalone", "onefile", "both"], default="standalone")
    ap.add_argument("--upx", action="store_true", help="Use UPX plugin when available (Windows)")
    ap.add_argument("--jobs", type=int, default=0)
    args = ap.parse_args()
    targets = ["standalone", "onefile"] if args.target == "both" else [args.target]
    for t in targets:
        build(t, use_upx=args.upx, jobs=args.jobs or None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
