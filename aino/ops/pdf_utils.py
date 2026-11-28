"""PDF utility operations: text, info, merge, split, rotate, compress, SVG."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..registry import Command, Context, exe, opt
from ..util import UsageError, as_int, normalize_pages, simple_page_range

COMPRESS_LEVELS = ("screen", "ebook", "printer", "prepress")


def build_pdf2txt(inputs: list[str], opts: Any, ctx: Context, out: object) -> list[Command]:
    argv = [exe(ctx, "pdftotext")]
    if opt(opts, "layout", False):
        argv.append("-layout")
    argv += [inputs[0], str(out.path)]
    return [Command(tuple(argv))]


def build_pdfinfo(inputs: list[str], opts: Any, ctx: Context, out: object) -> list[Command]:
    return [Command((exe(ctx, "pdfinfo"), inputs[0]), show_stdout=True)]


def build_pdfmerge(inputs: list[str], opts: Any, ctx: Context, out: object) -> list[Command]:
    if len(inputs) < 2:
        raise UsageError("pdfmerge needs at least two input PDFs")
    return [Command((exe(ctx, "pdfunite"), *inputs, str(out.path)))]


def build_pdfsplit(
    inputs: list[str], opts: Any, ctx: Context, out: object
) -> list[Command]:
    pages = opt(opts, "pages")
    every = opt(opts, "every")
    spec = normalize_pages(str(pages)) if pages is not None else None
    destination = str(Path(out.path) / "page-%d.pdf")

    # A single plain range can be handled directly by pdfseparate.
    if spec is not None and every is None:
        plain = simple_page_range(spec)
        if plain is not None:
            start, end = plain
            return [
                Command(
                    (
                        exe(ctx, "pdfseparate"),
                        "-f",
                        str(start),
                        "-l",
                        str(end),
                        inputs[0],
                        destination,
                    )
                )
            ]

    group_size = 1 if every is None else as_int(every, "--every")
    if group_size < 1:
        raise UsageError("--every must be at least 1")
    argv = [exe(ctx, "qpdf"), f"--split-pages={group_size}"]
    if spec is not None:
        argv += ["--empty", "--pages", inputs[0], spec, "--"]
    else:
        argv.append(inputs[0])
    argv.append(destination)
    return [Command(tuple(argv))]


def build_pdfrotate(
    inputs: list[str], opts: Any, ctx: Context, out: object
) -> list[Command]:
    degrees = as_int(inputs[1], "DEGREES")
    if degrees == 0:
        raise UsageError("DEGREES must not be zero")
    return [
        Command(
            (
                exe(ctx, "qpdf"),
                f"--rotate={degrees:+d}:1-z",
                inputs[0],
                str(out.path),
            )
        )
    ]


def build_pdfcompress(
    inputs: list[str], opts: Any, ctx: Context, out: object
) -> list[Command]:
    level = str(opt(opts, "level", "ebook"))
    if level not in COMPRESS_LEVELS:
        raise UsageError(f"--level must be one of: {', '.join(COMPRESS_LEVELS)}")
    argv = (
        exe(ctx, "gs"),
        "-sDEVICE=pdfwrite",
        f"-dPDFSETTINGS=/{level}",
        "-dNOPAUSE",
        "-dQUIET",
        "-dBATCH",
        f"-sOutputFile={out.path}",
        inputs[0],
    )
    return [Command(argv)]


def build_pdf2svg(
    inputs: list[str], opts: Any, ctx: Context, out: object
) -> list[Command]:
    argv = [exe(ctx, "pdftocairo"), "-svg"]
    page = opt(opts, "page")
    if page is not None:
        number = as_int(page, "--page")
        if number < 1:
            raise UsageError("--page must be at least 1")
        argv += ["-f", str(number), "-l", str(number)]
    argv += [inputs[0], str(out.path)]
    return [Command(tuple(argv))]


def build_pdf2pdfa(
    inputs: list[str], opts: Any, ctx: Context, out: object
) -> list[Command]:
    argv = (
        exe(ctx, "gs"),
        "-dPDFA=2",
        "-dPDFACompatibilityPolicy=1",
        "-dBATCH",
        "-dNOPAUSE",
        "-dQUIET",
        "-sColorConversionStrategy=RGB",
        "-sDEVICE=pdfwrite",
        f"-sOutputFile={out.path}",
        inputs[0],
    )
    return [Command(argv)]
