"""External engine discovery and installation hints.

aino is a thin frontend: it never implements a conversion algorithm itself.
Every engine is a locally installed program (or Python module), discovered
with :func:`shutil.which` or a short interpreter probe. The probe is what
makes ``pdf2docx`` usable from a pip/venv install as well as from Arch's
system Python.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Iterable
from functools import lru_cache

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
    "pdf2docx": "yay -S python-pdf2docx (or pip install pdf2docx)",
    "tesseract": "sudo pacman -S tesseract",
    "ocrmypdf": "sudo pacman -S ocrmypdf",
    "pandoc": "sudo pacman -S pandoc-cli",
    "typst": "sudo pacman -S typst",
    "xelatex": "sudo pacman -S texlive-xetex",
    "lualatex": "sudo pacman -S texlive-luatex",
    "pdflatex": "sudo pacman -S texlive-latex-base",
}


def hint(name: str) -> str:
    """Return the install command for an engine."""
    return HINTS.get(name, f"install {name}")


def binary(name: str) -> str:
    """Map an engine name to the command used to invoke it."""
    return {"pdf2docx": "python"}.get(name, name)


def candidate_interpreters() -> tuple[str, ...]:
    """Python interpreters to probe, most specific first.

    ``AINO_PDF2DOCX_PYTHON`` and ``AINO_PYTHON`` allow explicit overrides;
    ``sys._base_executable`` finds the system Python when aino itself runs
    inside a virtual environment.
    """
    candidates = (
        os.environ.get("AINO_PDF2DOCX_PYTHON"),
        os.environ.get("AINO_PYTHON"),
        sys.executable,
        getattr(sys, "_base_executable", None),
        shutil.which("python3"),
        "/usr/bin/python3",
    )
    seen: set[str] = set()
    result: list[str] = []
    for candidate in candidates:
        if candidate and candidate not in seen:
            seen.add(candidate)
            result.append(candidate)
    return tuple(result)


@lru_cache(maxsize=32)
def _probe_module(module: str, candidates: tuple[str, ...]) -> str | None:
    script = (
        "import importlib.util; "
        f"raise SystemExit(0 if importlib.util.find_spec({module!r}) else 1)"
    )
    for interpreter in candidates:
        try:
            result = subprocess.run(
                [interpreter, "-c", script],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=10,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result.returncode == 0:
            return interpreter
    return None


def module_interpreter(module: str) -> str | None:
    """Return an interpreter that can import *module*, if any."""
    return _probe_module(module, candidate_interpreters())


def module_command(module: str) -> tuple[str, ...] | None:
    """Return the ``python -m module`` prefix, or ``None`` if unavailable."""
    interpreter = module_interpreter(module)
    return (interpreter, "-m", module) if interpreter else None


def pdf2docx_command() -> tuple[str, ...] | None:
    """Preferred invocation for the pdf2docx engine.

    An explicit interpreter override wins; otherwise a standalone
    ``pdf2docx`` executable is preferred, followed by a module probe across
    the available Python interpreters.
    """
    override = os.environ.get("AINO_PDF2DOCX_PYTHON") or os.environ.get("AINO_PYTHON")
    if override:
        command = module_command("pdf2docx")
        if command and command[0] == override:
            return command
    cli = shutil.which("pdf2docx")
    if cli:
        return (cli,)
    return module_command("pdf2docx")


def installed(name: str) -> bool:
    """Whether *name* is usable on this machine."""
    if name == "pdf2docx":
        return pdf2docx_command() is not None
    return shutil.which(name) is not None


def require(name: str) -> str:
    """Return the engine's command name, or raise :class:`MissingEngine`."""
    if not installed(name):
        raise MissingEngine(name, hint(name))
    return binary(name)


def require_module(name: str) -> tuple[str, ...]:
    """Return the command prefix for *name*, or raise :class:`MissingEngine`."""
    command = pdf2docx_command() if name == "pdf2docx" else module_command(name)
    if command is None:
        raise MissingEngine(f"python module {name}", hint(name))
    return command


def missing(names: Iterable[str]) -> MissingEngine:
    """Build one error for a chain where none of *names* is available."""
    items = list(names)
    return MissingEngine(" / ".join(items), "; or ".join(hint(name) for name in items))
