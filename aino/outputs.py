"""Output path resolution and collision handling.

All ``-o`` semantics live here so they can be tested without invoking any
conversion engine.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from .util import OutputError, UsageError


class OutputKind(str, Enum):
    """Whether an operation produces a file, a directory, or nothing."""

    NONE = "none"
    SINGLE = "single"
    DIRECTORY = "directory"
    AUTO = "auto"  # exact file, or a directory when -o ends in / or exists


@dataclass
class OutputPlan:
    """A concrete output location plus the directories that must exist."""

    kind: OutputKind
    path: Path | None
    force: bool = False
    dirs: tuple[Path, ...] = field(default_factory=tuple)

    def ensure(self) -> None:
        """Create required directories. Idempotent."""
        for directory in self.dirs:
            directory.mkdir(parents=True, exist_ok=True)
        if self.kind is OutputKind.SINGLE and self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)


def resolve_output(
    inputs: Sequence[str],
    out_flag: str | None,
    kind: OutputKind,
    default_ext: str = "",
    *,
    force: bool = False,
    create: bool = False,
) -> OutputPlan:
    """Turn the raw ``-o`` value into a concrete :class:`OutputPlan`.

    ``create=True`` creates parent directories immediately; dry runs leave the
    filesystem untouched.
    """
    if not inputs:
        raise UsageError("cannot resolve an output path without an input")

    source = Path(inputs[0])

    if kind is OutputKind.AUTO:
        looks_like_dir = out_flag is not None and (
            out_flag.endswith(("/", os.sep)) or Path(out_flag).is_dir()
        )
        kind = OutputKind.DIRECTORY if looks_like_dir else OutputKind.SINGLE

    if kind is OutputKind.NONE:
        if out_flag is not None:
            raise UsageError("this operation does not accept -o")
        return OutputPlan(kind, None, force)

    if kind is OutputKind.SINGLE:
        if out_flag is None:
            path = source.with_suffix(default_ext or source.suffix)
        else:
            candidate = Path(out_flag)
            if out_flag.endswith(("/", os.sep)) or candidate.is_dir():
                path = candidate / f"{source.stem}{default_ext}"
            else:
                path = candidate
        if path.exists() and not force:
            raise OutputError(
                f"output already exists: {path} (use --force to overwrite)"
            )
        plan = OutputPlan(kind, path, force)
    elif kind is OutputKind.DIRECTORY:
        if out_flag is None:
            directory = source.parent / f"{source.stem}_aino"
        else:
            directory = Path(out_flag)
            if (
                directory.suffix
                and not out_flag.endswith(("/", os.sep))
                and not directory.is_dir()
            ):
                raise UsageError(
                    f"-o must be a directory for multi-output operations, got {out_flag!r}"
                )
        if directory.exists():
            if not directory.is_dir():
                raise OutputError(f"output path is not a directory: {directory}")
            if any(directory.iterdir()) and not force:
                raise OutputError(
                    f"output directory is not empty: {directory} "
                    "(use --force to overwrite)"
                )
        plan = OutputPlan(kind, directory, force, (directory,))
    else:  # pragma: no cover - guarded by the enum definition
        raise UsageError(f"unknown output kind: {kind}")

    if create:
        plan.ensure()
    return plan
