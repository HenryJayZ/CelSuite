#!/usr/bin/env python3
"""Nuitka entry point for CelSuite PC packaged builds (AppImage / Windows exe)."""

import sys

from main import main

if __name__ == "__main__":
    sys.exit(main())
