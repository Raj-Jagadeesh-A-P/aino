"""PDF ↔ raster image operations."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ..registry import Command, Context, exe, opt, prefer
from ..util import UsageError, as_int, natural_key

IMAGE_EXTS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".tif",
    ".tiff",
    ".bmp",
    ".gif",
}


def build_raster(fmt: str):
    """Factory for ``pdf2png`` / ``pdf2jpg``."""
    poppler_flag = "jpeg" if fmt == "jpg" else "png"

    def build(
        inputs: list[str], opts: Any, ctx: Context, out: object
    ) -> list[Command]:
        argv = [
            exe(ctx, "pdftoppm"),
            f"-{poppler_flag}",
            "-r",
            str(as_int(opt(opts, "dpi", 150), "--dpi")),
        ]
        quality = opt(opts, "quality")
        if poppler_flag == "jpeg" and quality is not None:
            value = as_int(quality, "--quality")
            if not 1 <= value <= 100:
                raise UsageError("--quality must be between 1 and 100")
            argv += ["-jpegopt", f"quality={value}"]

        page = opt(opts, "page")
        if page is not None:
            number = as_int(page, "--page")
            if number < 1:
                raise UsageError("--page must be at least 1")
            argv += ["-f", str(number), "-l", str(number), "-singlefile"]

        # pdftoppm takes a *prefix*; keep all pages inside the output directory.
        prefix = Path(out.path) / Path(inputs[0]).stem
        argv += [inputs[0], str(prefix)]
        return [Command(tuple(argv))]

    return build


def gather_images(inputs: Sequence[str], recursive: bool, order: str) -> list[Path]:
    """Expand input files/directories into a sorted list of image files."""
    found: list[Path] = []
    for raw in inputs:
        path = Path(raw)
        if path.is_dir():
            found.extend(path.rglob("*") if recursive else path.iterdir())
        else:
            found.append(path)

    images = [
        path
        for path in found
        if path.is_file() and path.suffix.lower() in IMAGE_EXTS
    ]
    if not images:
        raise UsageError("no supported images found in the given inputs")

    if order == "mtime":
        images.sort(key=lambda path: (path.stat().st_mtime, natural_key(path)))
    elif order == "name":
        images.sort(key=lambda path: path.name)
    elif order == "natural":
        images.sort(key=natural_key)
    else:
        raise UsageError("--order must be one of: name, natural, mtime")
    return images


def build_images_to_pdf(
    inputs: list[str], opts: Any, ctx: Context, out: object
) -> list[Command]:
    """Factory used by both ``png2pdf`` and ``jpg2pdf``."""
    images = gather_images(
        inputs, bool(opt(opts, "recursive", False)), str(opt(opts, "order", "natural"))
    )
    engine = prefer(ctx, ("img2pdf", "magick"))
    sources = tuple(str(path) for path in images)

    if engine == "img2pdf":
        argv = (
            exe(ctx, "img2pdf"),
            "--pagesize",
            str(opt(opts, "pagesize", "A4")),
            *sources,
            "-o",
            str(out.path),
        )
    else:
        argv = (exe(ctx, "magick"), *sources, str(out.path))
    return [Command(argv)]
