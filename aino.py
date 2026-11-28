#!/usr/bin/env python3
"""Launcher for aino, installed as /usr/bin/aino.

Works both from a source checkout (package next to this file) and from the
AUR install layout (package in /usr/lib/aino).
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if (_HERE / "aino" / "cli.py").is_file():
    sys.path.insert(0, str(_HERE))
else:
    sys.path.insert(0, "/usr/lib")

from aino.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
