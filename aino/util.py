"""Shared helpers and error types for aino."""

from __future__ import annotations

import re
import shlex
from collections.abc import Iterable, Sequence
from pathlib import Path

__all__ = [
    "AinoError",
    "EngineFailure",
    "MissingEngine",
    "OutputError",
    "UsageError",
    "as_int",
    "echo",
    "natural_key",
    "natural_sorted",
    "normalize_pages",
    "quote_command",
    "simple_page_range",
]


class AinoError(Exception):
    """An expected error that maps to a defined process exit status."""

    code = 1


class UsageError(AinoError):
    """Invalid command line, inputs, or option combination (exit 1)."""

    code = 1


class OutputError(AinoError):
    """Output collision or unwritable output path (exit 1)."""

    code = 1


class MissingEngine(AinoError):
    """A required conversion engine is not installed (exit 2)."""

    code = 2

    def __init__(self, engine: str, hint: str | None = None) -> None:
        self.engine = engine
        self.hint = hint
        detail = f" — install with: {hint}" if hint else ""
        super().__init__(f"missing engine '{engine}'{detail}")


class EngineFailure(AinoError):
    """An external conversion engine exited unsuccessfully (exit 3)."""

    code = 3

    def __init__(self, argv: Sequence[str], returncode: int) -> None:
        self.argv = tuple(argv)
        self.returncode = returncode
        super().__init__(
            f"engine failed with exit status {returncode}: {quote_command(argv)}"
        )


def echo(message: str = "", *, err: bool = False) -> None:
    """Write a line to stdout (default) or stderr."""
    import sys

    print(message, file=sys.stderr if err else sys.stdout)


def quote_command(argv: Iterable[str]) -> str:
    """Render a command for dry-run output and error messages."""
    return shlex.join(str(part) for part in argv)


def natural_key(value: Path | str) -> tuple[object, ...]:
    """Sort key where ``file2.png`` sorts before ``file10.png``."""
    return tuple(
        int(part) if part.isdigit() else part.lower()
        for part in re.split(r"(\d+)", str(value))
    )


def natural_sorted(paths: Iterable[Path]) -> list[Path]:
    return sorted(paths, key=natural_key)


def as_int(value: object, flag: str) -> int:
    """Parse an integer option, raising a friendly usage error on failure."""
    try:
        return int(str(value))
    except (TypeError, ValueError):
        raise UsageError(f"{flag} must be an integer, got {value!r}") from None


_PAGE_SPEC_RE = re.compile(r"[0-9,zZ]+(?:[-.,][0-9,zZ]+)*")
_SIMPLE_RANGE_RE = re.compile(r"(\d+)(?:-(\d+))?")


def normalize_pages(spec: str) -> str:
    """Validate a qpdf-style page selection such as ``1-5,7,9-z``."""
    cleaned = spec.strip()
    if not _PAGE_SPEC_RE.fullmatch(cleaned):
        raise UsageError(
            f"invalid page selection {spec!r}; expected e.g. '1-5', '1,3,7' or '2-z'"
        )
    return cleaned.replace("Z", "z")


def simple_page_range(spec: str) -> tuple[int, int] | None:
    """Return ``(start, end)`` if *spec* is one plain range, else ``None``."""
    match = _SIMPLE_RANGE_RE.fullmatch(spec)
    if not match:
        return None
    start = int(match.group(1))
    end = int(match.group(2) or start)
    if end < start:
        raise UsageError(f"invalid page range {spec!r}: end precedes start")
    return start, end
