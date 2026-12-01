"""Operation registry: the single source of truth for aino's commands.

Each operation declares its engines, output shape, accepted flags and a
*builder* that returns a list of :class:`Command` objects. ``--list`` and
shell completions are generated from this module; no documentation is
duplicated elsewhere.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from . import engines
from .outputs import OutputKind

# Descriptions of the global option names used when validating flags.
GLOBAL_FLAGS = frozenset(
    {"out", "force", "dry_run", "verbose", "version", "list", "op_names"}
)


@dataclass(frozen=True)
class Context:
    """Per-invocation state handed to operation builders."""

    scratch: Path
    dry_run: bool = False


@dataclass(frozen=True)
class Command:
    """One external command, possibly expanded at execution time.

    ``expander`` is used by operations whose exact commands depend on files
    created by an earlier step (for example OCR of each rasterized page).
    """

    argv: tuple[str, ...]
    description: str = ""
    expander: Callable[[Context], list[Command]] | None = None
    per_page: bool = False
    show_stdout: bool = False

    def commands(self, ctx: Context) -> list[Command]:
        if self.expander is None:
            return [self]
        return list(self.expander(ctx))


@dataclass(frozen=True)
class Operation:
    """A named conversion operation exposed on the command line."""

    name: str
    description: str
    input_kind: str  # file | files | images | file+degrees
    engines: tuple[str, ...]
    output_kind: OutputKind
    default_ext: str
    flags: tuple[str, ...]
    build: Callable[[list[str], argparse.Namespace, Context, object], list[Command]]


def opt(opts: argparse.Namespace, name: str, default: object = None) -> object:
    """Fetch an explicitly provided option, tolerating dashes in its name."""
    return getattr(opts, name.replace("-", "_"), default)


def exe(ctx: Context, engine: str) -> str:
    """Engine command name; skip installation checks during ``--dry-run``."""
    return engines.binary(engine) if ctx.dry_run else engines.require(engine)


def prefer(ctx: Context, names: Sequence[str]) -> str:
    """First available engine in *names*, or a combined missing-engine error."""
    if ctx.dry_run:
        return names[0]
    for name in names:
        if engines.installed(name):
            return name
    raise engines.missing(names)


def py_module(ctx: Context, module: str) -> tuple[str, ...]:
    """Return the invocation prefix for a Python module engine.

    The real command may be a standalone CLI or an interpreter-specific
    ``python -m`` call; dry runs use a stable placeholder instead.
    """
    if ctx.dry_run:
        return "python3", "-m", module
    return engines.require_module(module)


def find(name: str) -> Operation | None:
    return next((op for op in OPERATIONS if op.name == name), None)


def names() -> list[str]:
    return [op.name for op in OPERATIONS]


# Imported at the bottom to avoid a circular import: the ops modules use the
# dataclasses and helpers defined above.
from .ops import office, pdf_images, pdf_utils, text_ocr  # noqa: E402

OPERATIONS: tuple[Operation, ...] = (
    Operation(
        "pdf2png",
        "Render PDF pages to PNG images",
        "file",
        ("pdftoppm",),
        OutputKind.DIRECTORY,
        ".png",
        ("dpi", "page"),
        pdf_images.build_raster("png"),
    ),
    Operation(
        "pdf2jpg",
        "Render PDF pages to JPEG images",
        "file",
        ("pdftoppm",),
        OutputKind.DIRECTORY,
        ".jpg",
        ("dpi", "quality", "page"),
        pdf_images.build_raster("jpg"),
    ),
    Operation(
        "png2pdf",
        "Combine PNG images (or a directory) into a PDF",
        "images",
        ("img2pdf", "magick"),
        OutputKind.SINGLE,
        ".pdf",
        ("order", "recursive", "pagesize"),
        pdf_images.build_images_to_pdf,
    ),
    Operation(
        "jpg2pdf",
        "Combine JPEG images (or a directory) into a PDF",
        "images",
        ("img2pdf", "magick"),
        OutputKind.SINGLE,
        ".pdf",
        ("order", "recursive", "pagesize"),
        pdf_images.build_images_to_pdf,
    ),
    Operation(
        "pdf2txt",
        "Extract text from a PDF",
        "file",
        ("pdftotext",),
        OutputKind.SINGLE,
        ".txt",
        ("layout",),
        pdf_utils.build_pdf2txt,
    ),
    Operation(
        "pdfinfo",
        "Print PDF metadata and page count",
        "file",
        ("pdfinfo",),
        OutputKind.NONE,
        "",
        (),
        pdf_utils.build_pdfinfo,
    ),
    Operation(
        "pdfmerge",
        "Concatenate two or more PDFs",
        "files",
        ("pdfunite",),
        OutputKind.SINGLE,
        ".pdf",
        (),
        pdf_utils.build_pdfmerge,
    ),
    Operation(
        "pdfsplit",
        "Split a PDF into single pages or page groups",
        "file",
        ("pdfseparate", "qpdf"),
        OutputKind.DIRECTORY,
        ".pdf",
        ("pages", "every"),
        pdf_utils.build_pdfsplit,
    ),
    Operation(
        "pdfrotate",
        "Rotate all PDF pages by DEGREES",
        "file+degrees",
        ("qpdf",),
        OutputKind.SINGLE,
        ".pdf",
        (),
        pdf_utils.build_pdfrotate,
    ),
    Operation(
        "pdfcompress",
        "Downsize a PDF with a Ghostscript preset",
        "file",
        ("gs",),
        OutputKind.SINGLE,
        ".pdf",
        ("level",),
        pdf_utils.build_pdfcompress,
    ),
    Operation(
        "pdf2svg",
        "Convert a PDF page to SVG",
        "file",
        ("pdftocairo",),
        OutputKind.SINGLE,
        ".svg",
        ("page",),
        pdf_utils.build_pdf2svg,
    ),
    Operation(
        "pdf2pdfa",
        "Convert a PDF to archival PDF/A-2",
        "file",
        ("gs",),
        OutputKind.SINGLE,
        ".pdf",
        (),
        pdf_utils.build_pdf2pdfa,
    ),
    Operation(
        "office2pdf",
        "Convert Office documents (docx/xlsx/pptx/odt/…) to PDF",
        "files",
        ("soffice",),
        OutputKind.AUTO,
        ".pdf",
        (),
        office.build_office2pdf,
    ),
    Operation(
        "pdf2docx",
        "Convert a PDF to DOCX (lossy; best-effort layout)",
        "file",
        ("pdf2docx", "soffice", "pdftotext", "pandoc"),
        OutputKind.SINGLE,
        ".docx",
        ("engine",),
        office.build_pdf2docx,
    ),
    Operation(
        "ocr",
        "OCR an image or PDF into a searchable PDF",
        "file",
        ("ocrmypdf", "tesseract", "pdftoppm", "pdfunite"),
        OutputKind.SINGLE,
        ".pdf",
        ("lang", "dpi", "engine"),
        text_ocr.build_ocr,
    ),
    Operation(
        "md2pdf",
        "Render Markdown to PDF with pandoc",
        "files",
        ("pandoc", "typst"),
        OutputKind.SINGLE,
        ".pdf",
        ("pdf_engine",),
        text_ocr.build_text2pdf("markdown"),
    ),
    Operation(
        "html2pdf",
        "Render HTML to PDF with pandoc",
        "files",
        ("pandoc", "typst"),
        OutputKind.SINGLE,
        ".pdf",
        ("pdf_engine",),
        text_ocr.build_text2pdf("html"),
    ),
    Operation(
        "txt2pdf",
        "Render plain text to PDF with pandoc",
        "files",
        ("pandoc", "typst"),
        OutputKind.SINGLE,
        ".pdf",
        ("pdf_engine",),
        text_ocr.build_text2pdf("plain"),
    ),
)
