"""OCR and text/document → PDF operations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import engines
from ..registry import Command, Context, exe, opt, prefer
from ..util import AinoError, UsageError, as_int, natural_sorted


def build_text2pdf(fmt: str):
    """Factory for ``md2pdf`` / ``html2pdf`` / ``txt2pdf``."""

    def build(
        inputs: list[str], opts: Any, ctx: Context, out: object
    ) -> list[Command]:
        pandoc = exe(ctx, "pandoc")
        pdf_engine = str(opt(opts, "pdf-engine", "typst"))
        if not ctx.dry_run:
            engines.require(pdf_engine)
        argv = [pandoc, "-f", fmt, *inputs]
        argv += [f"--pdf-engine={pdf_engine}", "-o", str(out.path)]
        return [Command(tuple(argv))]

    return build


def _tesseract_pdf_chain(
    source: str, output: object, ctx: Context, lang: str, dpi: int
) -> list[Command]:
    """Rasterize a PDF, OCR every page, then merge the OCR pages."""
    scratch = ctx.scratch / "ocr"
    scratch.mkdir(parents=True, exist_ok=True)
    prefix = scratch / "page"
    raster = Command(
        (
            exe(ctx, "pdftoppm"),
            "-png",
            "-r",
            str(dpi),
            source,
            str(prefix),
        ),
        description="rasterize PDF pages for OCR",
    )

    def expand(current: Context) -> list[Command]:
        pages = natural_sorted(scratch.glob("page-*.png"))
        if not pages:
            raise AinoError("OCR rasterization produced no page images")
        commands: list[Command] = []
        ocr_pdfs: list[str] = []
        for page in pages:
            target = scratch / page.stem
            commands.append(
                Command(
                    (
                        exe(current, "tesseract"),
                        str(page),
                        str(target),
                        "pdf",
                        "-l",
                        lang,
                    )
                )
            )
            ocr_pdfs.append(f"{target}.pdf")
        commands.append(
            Command((exe(current, "pdfunite"), *ocr_pdfs, str(output.path)))
        )
        return commands

    placeholder = Command(
        (
            "tesseract",
            "<page>.png",
            "<stem>",
            "pdf",
            "-l",
            lang,
        ),
        description="OCR each page, then merge into one searchable PDF",
        expander=expand,
        per_page=True,
    )
    return [raster, placeholder]


def build_ocr(inputs: list[str], opts: Any, ctx: Context, out: object) -> list[Command]:
    source = inputs[0]
    lang = str(opt(opts, "lang", "eng"))
    if out.path.suffix.lower() != ".pdf":
        raise UsageError("ocr output must be a .pdf file")

    if Path(source).suffix.lower() != ".pdf":
        return [
            Command(
                (
                    exe(ctx, "tesseract"),
                    source,
                    str(Path(out.path).with_suffix("")),
                    "pdf",
                    "-l",
                    lang,
                )
            )
        ]

    dpi = as_int(opt(opts, "dpi", 300), "--dpi")
    if dpi < 1:
        raise UsageError("--dpi must be at least 1")
    requested = str(opt(opts, "engine", "auto"))
    if requested == "auto":
        engine = prefer(ctx, ("ocrmypdf", "tesseract"))
    elif requested in ("ocrmypdf", "tesseract"):
        engine = requested
        if not ctx.dry_run:
            engines.require(engine)
    else:
        raise UsageError("--engine must be auto, ocrmypdf or tesseract")

    if engine == "ocrmypdf":
        return [Command((exe(ctx, "ocrmypdf"), "-l", lang, source, str(out.path)))]
    return _tesseract_pdf_chain(source, out, ctx, lang, dpi)
