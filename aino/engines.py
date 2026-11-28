"""External engine discovery and installation hints.

aino is a thin frontend: it never implements a conversion algorithm itself.
Every engine is a locally installed program (or Python module), discovered
with :func:`shutil.which` / :func:`importlib.util.find_spec`.
"""

from __future__ import annotations

import importlib.util
import shutil
import sys
from collections.abc import Iterable

from .util import MissingEngine

HINTS: dict[str, str] = {
    "pdftoppm": "sudo pacman -S poppler",
    "pdftocairo": "sudo pacman -S poppler",
    "pdfinfo": "sudo pacman -S poppler",
    "pdfseparate": "sudo pacman -S poppler",
    "pdfunite": "sudo pacman -S poppler",
    "pdftotext": "sudo pacman -S poppler",
    "qpdf": "sudo pacman -S qpdf",
    "gs": "sudo pacman -S ghostscript",
    "magick": "sudo pacman -S imagemagick",
    "img2pdf": "sudo pacman -S img2pdf",
    "soffice": "sudo pacman -S libreoffice-fresh",
    "pdf2docx": "yay -S python-pdf2docx",
    "tesseract": "sudo pacman -S tesseract",
    "ocrmypdf": "sudo pacman -S ocrmypdf",
    "pandoc": "sudo pacman -S pandoc-cli",
    "typst": "sudo pacman -S typst",
    "xelatex": "sudo pacman -S texlive-xetex",
    "lualatex": "sudo pacman -S texlive-luatex",
    "pdflatex": "sudo pacman -S texlive-latex-base",
}


def hint(name: str) -> str:
    """Return the Arch install command for an engine."""
    return HINTS.get(name, f"install {name}")


def binary(name: str) -> str:
    """Map an engine name to the command used to invoke it."""
    return {"pdf2docx": "python"}.get(name, name)


def installed(name: str) -> bool:
    """Whether *name* is usable on this machine."""
    if name == "pdf2docx":
        try:
            return importlib.util.find_spec("pdf2docx") is not None
        except (ImportError, ValueError):
            return False
    return shutil.which(name) is not None


def require(name: str) -> str:
    """Return the engine's command name, or raise :class:`MissingEngine`."""
    if not installed(name):
        raise MissingEngine(name, hint(name))
    return binary(name)


def require_module(name: str) -> str:
    """Return the Python interpreter if *name* is importable."""
    try:
        found = importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        found = False
    if not found:
        raise MissingEngine(f"python module {name}", hint(name))
    return sys.executable


def missing(names: Iterable[str]) -> MissingEngine:
    """Build one error for a chain where none of *names* is available."""
    items = list(names)
    return MissingEngine(" / ".join(items), "; or ".join(hint(name) for name in items))
