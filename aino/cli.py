"""Command-line front end for aino."""

from __future__ import annotations

import argparse
import difflib
import subprocess
import sys
import tempfile
from pathlib import Path

from . import __version__, engines, registry
from .outputs import resolve_output
from .registry import opt
from .util import (
    AinoError,
    EngineFailure,
    MissingEngine,
    UsageError,
    as_int,
    echo,
    quote_command,
)

OP_OPTION_SPECS: tuple[tuple[str, dict[str, object]], ...] = (
    ("--dpi", {"type": int, "metavar": "N", "help": "render DPI (default: 150)"}),
    ("--quality", {"type": int, "metavar": "N", "help": "JPEG quality 1-100"}),
    ("--page", {"type": int, "metavar": "N", "help": "process only page N"}),
    ("--pages", {"metavar": "RANGE", "help": "page selection, e.g. 1-5,7,9-z"}),
    ("--every", {"type": int, "metavar": "N", "help": "group N pages per output file"}),
    (
        "--level",
        {
            "choices": ("screen", "ebook", "printer", "prepress"),
            "help": "Ghostscript compression preset (default: ebook)",
        },
    ),
    (
        "--order",
        {
            "choices": ("name", "natural", "mtime"),
            "help": "image batch order (default: natural)",
        },
    ),
    ("--recursive", {"action": "store_true", "help": "include subdirectories"}),
    ("--lang", {"metavar": "LANG", "help": "OCR language (default: eng)"}),
    ("--engine", {"metavar": "NAME", "help": "force a specific engine chain"}),
    (
        "--pdf-engine",
        {"metavar": "ENGINE", "help": "pandoc PDF engine (default: typst)"},
    ),
    ("--pagesize", {"metavar": "SIZE", "help": "img2pdf page size (default: A4)"}),
    ("--layout", {"action": "store_true", "help": "preserve PDF layout in text"}),
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aino",
        description="Offline all-in-one converter for PDF, images, documents and OCR.",
        epilog=(
            "examples:\n"
            "  aino pdf2png report.pdf -o scans/ --dpi 200\n"
            "  aino jpg2pdf photo1.jpg photo2.jpg -o photos.pdf\n"
            "  aino pdfmerge a.pdf b.pdf -o merged.pdf\n"
            "  aino pdfrotate report.pdf 90 -o rotated.pdf\n"
            "  aino office2pdf contract.docx -o out/\n"
            "\nRun 'aino --list' for every operation and its engines."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("operation", nargs="?", help="operation to run (see --list)")
    parser.add_argument("inputs", nargs="*", metavar="INPUT", help="input file(s)")
    parser.add_argument(
        "-o", "--out", metavar="PATH", default=argparse.SUPPRESS,
        help="output file or directory (trailing / forces a directory)",
    )
    parser.add_argument(
        "--force", action="store_true", default=argparse.SUPPRESS,
        help="overwrite existing outputs",
    )
    parser.add_argument(
        "--dry-run", action="store_true", default=argparse.SUPPRESS,
        help="print engine commands without executing them",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", default=argparse.SUPPRESS,
        help="show engine commands and their output",
    )
    parser.add_argument(
        "--version", action="store_true", default=argparse.SUPPRESS,
        help="print version and license",
    )
    parser.add_argument(
        "--list", action="store_true", default=argparse.SUPPRESS,
        help="list operations, required engines and installation status",
    )
    parser.add_argument(
        "--op-names", action="store_true", default=argparse.SUPPRESS,
        help=argparse.SUPPRESS,
    )
    for flag, kwargs in OP_OPTION_SPECS:
        parser.add_argument(flag, default=argparse.SUPPRESS, **kwargs)
    return parser


def print_version() -> None:
    echo(f"aino {__version__}")
    echo("License: GPL-3.0-or-later")


def print_operations() -> None:
    echo(f"aino {__version__} — available operations")
    echo()
    for operation in registry.OPERATIONS:
        echo(f"  {operation.name:<14} {operation.description}")
        states = ", ".join(
            f"{engine} [{'installed' if engines.installed(engine) else 'missing'}]"
            for engine in operation.engines
        )
        echo(f"  {'':<14} engines: {states}")
    echo()
    echo("Global options: -o/--out, --force, --dry-run, -v/--verbose, --version")
    echo("Run 'aino --help' for the full option list.")


def validate_flags(operation: registry.Operation, opts: argparse.Namespace) -> None:
    explicit = set(vars(opts)) - {"operation", "inputs"}
    allowed = registry.GLOBAL_FLAGS | set(operation.flags)
    extra = explicit - allowed
    if extra:
        flags = ", ".join("--" + name.replace("_", "-") for name in sorted(extra))
        raise UsageError(f"option(s) not valid for {operation.name}: {flags}")


def validate_inputs(operation: registry.Operation, inputs: list[str]) -> None:
    if not inputs:
        raise UsageError(f"{operation.name} needs at least one input")

    if operation.input_kind == "file+degrees":
        if len(inputs) != 2:
            raise UsageError(
                f"usage: aino {operation.name} INPUT.pdf DEGREES -o OUT.pdf"
            )
        as_int(inputs[1], "DEGREES")
        files = [inputs[0]]
    else:
        files = inputs

    for raw in files:
        path = Path(raw)
        if not path.exists():
            raise UsageError(f"input does not exist: {raw}")
        if operation.input_kind in ("file", "file+degrees") and not path.is_file():
            raise UsageError(f"expected a file, got a directory: {raw}")
        if operation.input_kind == "images" and path.is_dir() and not any(path.iterdir()):
            raise UsageError(f"input directory is empty: {raw}")


def execute(command: registry.Command, *, verbose: bool) -> None:
    """Run one command, surfacing stdout for informational operations."""
    argv = list(command.argv)
    if verbose:
        echo("+ " + quote_command(argv), err=True)
    try:
        proc = subprocess.run(argv, text=True, capture_output=not verbose, check=False)
    except FileNotFoundError:
        raise MissingEngine(argv[0], engines.hint(argv[0])) from None
    except OSError as exc:
        raise EngineFailure(argv, -1) from exc

    if verbose or command.show_stdout:
        if proc.stdout:
            echo(proc.stdout.rstrip())
    if verbose and proc.stderr:
        echo(proc.stderr.rstrip(), err=True)
    if proc.returncode != 0:
        if not verbose and proc.stderr:
            echo(proc.stderr.rstrip(), err=True)
        raise EngineFailure(argv, proc.returncode)


def run(argv: list[str] | None = None) -> int:
    parser = build_parser()
    opts = parser.parse_args(argv)

    if opt(opts, "version", False):
        print_version()
        return 0
    if opt(opts, "list", False):
        print_operations()
        return 0
    if opt(opts, "op_names", False):
        for name in registry.names():
            echo(name)
        return 0

    name = opts.operation
    if not name:
        parser.print_help()
        echo("aino: error: missing operation", err=True)
        return 1

    operation = registry.find(name)
    if operation is None:
        suggestions = difflib.get_close_matches(name, registry.names(), n=3)
        hint = f" Did you mean: {', '.join(suggestions)}?" if suggestions else ""
        raise UsageError(
            f"unknown operation '{name}'.{hint} Run 'aino --list' to see options."
        )

    validate_flags(operation, opts)
    validate_inputs(operation, opts.inputs)

    dry_run = bool(opt(opts, "dry_run", False))
    out = resolve_output(
        opts.inputs,
        str(opt(opts, "out")) if opt(opts, "out") is not None else None,
        operation.output_kind,
        operation.default_ext,
        force=bool(opt(opts, "force", False)),
        create=not dry_run,
    )

    with tempfile.TemporaryDirectory(prefix="aino-") as tmp:
        ctx = registry.Context(Path(tmp), dry_run)
        commands = operation.build(opts.inputs, opts, ctx, out)
        verbose = bool(opt(opts, "verbose", False))
        for command in commands:
            for concrete in command.commands(ctx):
                if dry_run:
                    suffix = (
                        f"  # {concrete.description}" if concrete.description else ""
                    )
                    echo(quote_command(concrete.argv) + suffix)
                    if concrete.per_page:
                        echo("  # expanded for each page at run time")
                else:
                    execute(concrete, verbose=verbose)
    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        return run(argv)
    except AinoError as exc:
        echo(f"aino: error: {exc}", err=True)
        return exc.code
    except ValueError as exc:
        echo(f"aino: error: {exc}", err=True)
        return 1
    except KeyboardInterrupt:
        echo("aino: interrupted", err=True)
        return 130
