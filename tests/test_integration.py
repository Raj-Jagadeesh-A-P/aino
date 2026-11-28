"""Dry-run and end-to-end integration tests.

Real conversions run only when the corresponding engine is installed; the
dry-run suite always runs and verifies command construction without any
optional engine.
"""

from __future__ import annotations

import contextlib
import io
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

from aino import cli

GS = shutil.which("gs")
MAGICK = shutil.which("magick")


def make_docx(path: Path) -> None:
    """Write a tiny valid Office Open XML document without extra deps."""
    types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""
    rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""
    document = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:body><w:p><w:r><w:t>Hello from docx</w:t></w:r></w:p></w:body></w:document>"""
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", document)


@unittest.skipUnless(GS and MAGICK, "gs and magick are required to build fixtures")
class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory(prefix="aino-tests-")
        cls.root = Path(cls.tmp.name)
        cls.pdf = cls.root / "sample.pdf"
        postscript = cls.root / "sample.ps"
        postscript.write_text(
            "%!PS\n"
            "/Times-Roman findfont 14 scalefont setfont\n"
            "72 72 moveto (Hello aino) show\nshowpage\n"
            "/Times-Roman findfont 14 scalefont setfont\n"
            "72 72 moveto (Second page) show\nshowpage\n",
            encoding="utf-8",
        )
        subprocess.run(
            [GS, "-q", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite",
             f"-o{cls.pdf}", str(postscript)],
            check=True,
        )
        cls.png = cls.root / "image.png"
        subprocess.run(
            [MAGICK, "-size", "40x40", "xc:white", str(cls.png)], check=True
        )
        cls.docx = cls.root / "contract.docx"
        make_docx(cls.docx)
        cls.md = cls.root / "notes.md"
        cls.md.write_text("# Notes\n\nHello aino.\n", encoding="utf-8")
        cls.txt = cls.root / "notes.txt"
        cls.txt.write_text("Hello aino.\n", encoding="utf-8")
        cls.html = cls.root / "notes.html"
        cls.html.write_text("<h1>Notes</h1><p>Hello aino.</p>", encoding="utf-8")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def cli(self, *args: str) -> tuple[int, str, str]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = cli.main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def assert_ok(self, code: int, stderr: str) -> None:
        self.assertEqual(code, 0, stderr)

    def test_dry_run_covers_every_operation(self) -> None:
        root = self.root
        cases = [
            ["pdf2png", str(self.pdf), "-o", str(root / "dry/png/"), "--dpi", "120"],
            ["pdf2jpg", str(self.pdf), "-o", str(root / "dry/jpg/"), "--quality", "80"],
            ["png2pdf", str(self.png), "-o", str(root / "dry/images.pdf")],
            ["jpg2pdf", str(self.png), "-o", str(root / "dry/images2.pdf")],
            ["pdf2txt", str(self.pdf), "-o", str(root / "dry/text.txt"), "--layout"],
            ["pdfinfo", str(self.pdf)],
            ["pdfmerge", str(self.pdf), str(self.pdf), "-o", str(root / "dry/merged.pdf")],
            ["pdfsplit", str(self.pdf), "-o", str(root / "dry/split/"), "--pages", "1-2"],
            ["pdfsplit", str(self.pdf), "-o", str(root / "dry/split2/"), "--every", "2"],
            ["pdfrotate", str(self.pdf), "90", "-o", str(root / "dry/rotated.pdf")],
            ["pdfcompress", str(self.pdf), "-o", str(root / "dry/small.pdf")],
            ["pdf2svg", str(self.pdf), "-o", str(root / "dry/page.svg"), "--page", "1"],
            ["pdf2pdfa", str(self.pdf), "-o", str(root / "dry/a.pdf")],
            ["office2pdf", str(self.docx), "-o", str(root / "dry/office/")],
            ["office2pdf", str(self.docx), "-o", str(root / "dry/office.pdf")],
            ["pdf2docx", str(self.pdf), "-o", str(root / "dry/doc.docx")],
            ["ocr", str(self.pdf), "-o", str(root / "dry/ocr.pdf"), "--lang", "eng"],
            ["ocr", str(self.png), "-o", str(root / "dry/imgocr.pdf")],
            ["md2pdf", str(self.md), "-o", str(root / "dry/md.pdf"), "--pdf-engine", "typst"],
            ["html2pdf", str(self.html), "-o", str(root / "dry/html.pdf")],
            ["txt2pdf", str(self.txt), "-o", str(root / "dry/txt.pdf")],
        ]
        for args in cases:
            with self.subTest(operation=args[0]):
                code, stdout, stderr = self.cli(*args, "--dry-run")
                self.assert_ok(code, stderr)
                self.assertTrue(stdout.strip(), f"no commands printed for {args[0]}")

    @unittest.skipUnless(shutil.which("pdftoppm"), "poppler not installed")
    def test_pdf_to_images(self) -> None:
        outdir = self.root / "rendered"
        code, _, stderr = self.cli(
            "pdf2png", str(self.pdf), "-o", str(outdir), "--dpi", "100"
        )
        self.assert_ok(code, stderr)
        self.assertTrue((outdir / "sample-1.png").is_file())
        self.assertTrue((outdir / "sample-2.png").is_file())

    @unittest.skipUnless(shutil.which("pdftotext"), "poppler not installed")
    def test_pdf_to_text(self) -> None:
        out = self.root / "extracted.txt"
        code, _, stderr = self.cli(
            "pdf2txt", str(self.pdf), "-o", str(out), "--layout"
        )
        self.assert_ok(code, stderr)
        self.assertIn("Hello aino", out.read_text(encoding="utf-8"))

    @unittest.skipUnless(shutil.which("pdfinfo"), "poppler not installed")
    def test_pdfinfo_prints_metadata(self) -> None:
        code, stdout, stderr = self.cli("pdfinfo", str(self.pdf))
        self.assert_ok(code, stderr)
        self.assertIn("Pages:", stdout)

    @unittest.skipUnless(shutil.which("pdfunite"), "poppler not installed")
    def test_merge_and_split(self) -> None:
        merged = self.root / "merged.pdf"
        code, _, stderr = self.cli(
            "pdfmerge", str(self.pdf), str(self.pdf), "-o", str(merged)
        )
        self.assert_ok(code, stderr)
        info = subprocess.run(
            ["pdfinfo", str(merged)], capture_output=True, text=True, check=True
        ).stdout
        self.assertIn("Pages:           4", info)

        outdir = self.root / "split-pages"
        code, _, stderr = self.cli(
            "pdfsplit", str(self.pdf), "-o", str(outdir), "--pages", "1-2"
        )
        self.assert_ok(code, stderr)
        self.assertTrue((outdir / "page-1.pdf").is_file())
        self.assertTrue((outdir / "page-2.pdf").is_file())

    @unittest.skipUnless(shutil.which("qpdf"), "qpdf not installed")
    def test_rotate_and_every_split(self) -> None:
        rotated = self.root / "rotated.pdf"
        code, _, stderr = self.cli(
            "pdfrotate", str(self.pdf), "90", "-o", str(rotated)
        )
        self.assert_ok(code, stderr)
        self.assertTrue(rotated.is_file())

        outdir = self.root / "split-groups"
        code, _, stderr = self.cli(
            "pdfsplit", str(self.pdf), "-o", str(outdir), "--every", "2"
        )
        self.assert_ok(code, stderr)
        self.assertTrue((outdir / "page-1-2.pdf").is_file())

    @unittest.skipUnless(shutil.which("gs"), "ghostscript not installed")
    def test_compress_and_pdfa(self) -> None:
        for operation, name in (("pdfcompress", "small.pdf"), ("pdf2pdfa", "archive.pdf")):
            with self.subTest(operation=operation):
                out = self.root / name
                code, _, stderr = self.cli(operation, str(self.pdf), "-o", str(out))
                self.assert_ok(code, stderr)
                self.assertTrue(out.is_file())

    @unittest.skipUnless(shutil.which("magick"), "imagemagick not installed")
    def test_images_to_pdf(self) -> None:
        out = self.root / "from-image.pdf"
        code, _, stderr = self.cli("png2pdf", str(self.png), "-o", str(out))
        self.assert_ok(code, stderr)
        self.assertTrue(out.is_file())

    @unittest.skipUnless(shutil.which("soffice"), "libreoffice not installed")
    def test_office_to_pdf(self) -> None:
        outdir = self.root / "office-output"
        code, _, stderr = self.cli(
            "office2pdf", str(self.docx), "-o", str(outdir) + "/"
        )
        self.assert_ok(code, stderr)
        self.assertTrue((outdir / "contract.pdf").is_file())

    @unittest.skipUnless(shutil.which("soffice"), "libreoffice not installed")
    def test_pdf_to_docx_libreoffice_fallback(self) -> None:
        out = self.root / "from-pdf.docx"
        code, _, stderr = self.cli(
            "pdf2docx", str(self.pdf), "-o", str(out), "--engine", "libreoffice"
        )
        self.assert_ok(code, stderr)
        self.assertTrue(out.is_file())

    @unittest.skipUnless(shutil.which("tesseract"), "tesseract not installed")
    def test_ocr_image(self) -> None:
        out = self.root / "ocr-image.pdf"
        code, _, stderr = self.cli("ocr", str(self.png), "-o", str(out))
        self.assert_ok(code, stderr)
        self.assertTrue(out.is_file())

    @unittest.skipUnless(
        shutil.which("tesseract") and shutil.which("pdftoppm"),
        "tesseract and poppler not installed",
    )
    def test_ocr_pdf_tesseract_chain(self) -> None:
        out = self.root / "ocr-pdf.pdf"
        code, _, stderr = self.cli(
            "ocr", str(self.pdf), "-o", str(out), "--engine", "tesseract",
            "--dpi", "150",
        )
        self.assert_ok(code, stderr)
        self.assertTrue(out.is_file())

    def test_collision_requires_force(self) -> None:
        out = self.root / "collision.txt"
        out.write_text("keep", encoding="utf-8")
        code, _, _ = self.cli("pdf2txt", str(self.pdf), "-o", str(out))
        self.assertEqual(code, 1)
        self.assertEqual(out.read_text(encoding="utf-8"), "keep")
        code, _, stderr = self.cli(
            "pdf2txt", str(self.pdf), "-o", str(out), "--force"
        )
        self.assert_ok(code, stderr)


if __name__ == "__main__":
    unittest.main()
