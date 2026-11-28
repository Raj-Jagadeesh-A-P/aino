"""Office ↔ PDF operations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..outputs import OutputKind
from ..registry import Command, Context, exe, opt, prefer, py_module
from ..util import UsageError


def build_office2pdf(
    inputs: list[str], opts: Any, ctx: Context, out: object
) -> list[Command]:
    """LibreOffice headless conversion, with an explicit file output via mv."""
    if out.kind is OutputKind.SINGLE and len(inputs) > 1:
        raise UsageError(
            "office2pdf with an exact file output accepts one input; "
            "use -o DIR/ for multiple files"
        )

    if out.kind is OutputKind.DIRECTORY:
        outdir = Path(out.path)
    else:
        outdir = ctx.scratch / "office"
        outdir.mkdir(parents=True, exist_ok=True)

    soffice = exe(ctx, "soffice")
    commands: list[Command] = []
    for raw in inputs:
        source = Path(raw)
        commands.append(
            Command(
                (
                    soffice,
                    "--headless",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(outdir),
                    str(source),
                )
            )
        )
        if out.kind is OutputKind.SINGLE:
            produced = outdir / f"{source.stem}.pdf"
            commands.append(Command(("mv", str(produced), str(out.path))))
    return commands


def build_pdf2docx(
    inputs: list[str], opts: Any, ctx: Context, out: object
) -> list[Command]:
    """Convert PDF → DOCX through the best available engine.

    Preference order is python-pdf2docx, LibreOffice Draw import, then a
    pdftotext + pandoc plain-text fallback. All three are inherently lossy
    for complex layouts; this is documented in the README.
    """
    requested = str(opt(opts, "engine", "auto"))
    choices = ("pdf2docx", "libreoffice", "text")
    if requested not in ("auto", *choices):
        raise UsageError(
            f"--engine must be auto or one of: {', '.join(choices)}"
        )
    engine = (
        prefer(ctx, ("pdf2docx", "soffice", "pandoc"))
        if requested == "auto"
        else requested
    )
    source = inputs[0]
    stem = Path(source).stem
    scratch = ctx.scratch / "docx"
    scratch.mkdir(parents=True, exist_ok=True)

    if engine == "pdf2docx":
        return [
            Command((*py_module(ctx, "pdf2docx"), "convert", source, str(out.path)))
        ]

    if engine == "libreoffice":
        produced = scratch / f"{stem}.docx"
        return [
            Command(
                (
                    exe(ctx, "soffice"),
                    "--headless",
                    "--convert-to",
                    "docx",
                    "--infilter=writer_pdf_import",
                    "--outdir",
                    str(scratch),
                    source,
                )
            ),
            Command(("mv", str(produced), str(out.path))),
        ]

    # Plain-text fallback: deliberately simple, useful for text-heavy PDFs.
    text = scratch / f"{stem}.txt"
    return [
        Command((exe(ctx, "pdftotext"), "-layout", source, str(text))),
        Command(
            (
                exe(ctx, "pandoc"),
                "-f",
                "plain",
                "-t",
                "docx",
                str(text),
                "-o",
                str(out.path),
            )
        ),
    ]
