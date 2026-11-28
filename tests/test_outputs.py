"""Tests for output resolution and collision handling."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from aino.outputs import OutputKind, resolve_output
from aino.util import OutputError, UsageError


class OutputTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_single_default_uses_input_directory(self) -> None:
        source = self.root / "report.pdf"
        plan = resolve_output([str(source)], None, OutputKind.SINGLE, ".txt")
        self.assertEqual(plan.path, self.root / "report.txt")

    def test_single_exact_file_is_used_verbatim(self) -> None:
        plan = resolve_output(
            [str(self.root / "report.pdf")],
            str(self.root / "custom.txt"),
            OutputKind.SINGLE,
            ".txt",
        )
        self.assertEqual(plan.path, self.root / "custom.txt")

    def test_trailing_slash_selects_filename_inside_directory(self) -> None:
        outdir = self.root / "texts"
        plan = resolve_output(
            [str(self.root / "report.pdf")],
            str(outdir) + "/",
            OutputKind.SINGLE,
            ".txt",
        )
        self.assertEqual(plan.path, outdir / "report.txt")

    def test_existing_directory_is_accepted_for_single_output(self) -> None:
        outdir = self.root / "texts"
        outdir.mkdir()
        plan = resolve_output(
            [str(self.root / "report.pdf")], str(outdir), OutputKind.SINGLE, ".txt"
        )
        self.assertEqual(plan.path, outdir / "report.txt")

    def test_collision_refused_unless_forced(self) -> None:
        target = self.root / "report.txt"
        target.write_text("existing", encoding="utf-8")
        args = ([str(self.root / "report.pdf")], str(target), OutputKind.SINGLE, ".txt")
        with self.assertRaises(OutputError):
            resolve_output(*args)
        plan = resolve_output(*args, force=True)
        self.assertEqual(plan.path, target)

    def test_directory_default_is_beside_input(self) -> None:
        source = self.root / "report.pdf"
        plan = resolve_output([str(source)], None, OutputKind.DIRECTORY, ".png")
        self.assertEqual(plan.path, self.root / "report_aino")

    def test_nonempty_directory_refused_unless_forced(self) -> None:
        outdir = self.root / "pages"
        outdir.mkdir()
        (outdir / "old.png").write_bytes(b"old")
        args = ([str(self.root / "report.pdf")], str(outdir), OutputKind.DIRECTORY)
        with self.assertRaises(OutputError):
            resolve_output(*args)
        resolve_output(*args, force=True)

    def test_directory_output_rejects_file_like_path(self) -> None:
        with self.assertRaises(UsageError):
            resolve_output(
                [str(self.root / "report.pdf")],
                str(self.root / "pages.pdf"),
                OutputKind.DIRECTORY,
            )

    def test_parent_directories_created_only_when_requested(self) -> None:
        nested = self.root / "a" / "b" / "out.txt"
        plan = resolve_output(
            [str(self.root / "report.pdf")], str(nested), OutputKind.SINGLE, ".txt"
        )
        self.assertFalse(nested.parent.exists())
        plan.ensure()
        self.assertTrue(nested.parent.is_dir())

    def test_none_output_rejects_out_flag(self) -> None:
        with self.assertRaises(UsageError):
            resolve_output(
                [str(self.root / "report.pdf")], "x.txt", OutputKind.NONE
            )
        plan = resolve_output([str(self.root / "report.pdf")], None, OutputKind.NONE)
        self.assertIsNone(plan.path)

    def test_auto_output_resolves_to_file_or_directory(self) -> None:
        source = str(self.root / "contract.docx")
        file_plan = resolve_output([source], str(self.root / "exact.pdf"), OutputKind.AUTO, ".pdf")
        self.assertIs(file_plan.kind, OutputKind.SINGLE)
        dir_plan = resolve_output([source], str(self.root / "out") + "/", OutputKind.AUTO, ".pdf")
        self.assertIs(dir_plan.kind, OutputKind.DIRECTORY)
        self.assertEqual(dir_plan.path, self.root / "out")

    def test_dry_run_creates_nothing(self) -> None:
        outdir = self.root / "pages"
        resolve_output(
            [str(self.root / "report.pdf")],
            str(outdir),
            OutputKind.DIRECTORY,
            create=False,
        )
        self.assertFalse(outdir.exists())


if __name__ == "__main__":
    unittest.main()
