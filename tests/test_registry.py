"""Tests for registry integrity, CLI metadata and error handling."""

from __future__ import annotations

import contextlib
import io
import unittest
from pathlib import Path

from aino import cli, engines, registry
from aino.outputs import OutputKind
from aino.util import MissingEngine


class RegistryTests(unittest.TestCase):
    def test_names_are_unique_and_nonempty(self) -> None:
        names = registry.names()
        self.assertEqual(len(names), len(set(names)))
        self.assertGreater(len(names), 10)

    def test_every_operation_is_well_formed(self) -> None:
        option_dests = {
            flag.removeprefix("--").replace("-", "_")
            for flag, _ in cli.OP_OPTION_SPECS
        }
        for operation in registry.OPERATIONS:
            with self.subTest(operation=operation.name):
                self.assertTrue(callable(operation.build))
                self.assertTrue(operation.description)
                self.assertIsInstance(operation.engines, tuple)
                self.assertIsInstance(operation.output_kind, OutputKind)
                if operation.output_kind is not OutputKind.NONE:
                    self.assertTrue(operation.default_ext.startswith("."))
                else:
                    self.assertEqual(operation.default_ext, "")
                self.assertTrue(set(operation.flags) <= option_dests)
                for engine in operation.engines:
                    self.assertIn(engine, engines.HINTS)
                self.assertIs(registry.find(operation.name), operation)

    def test_find_returns_none_for_unknown_name(self) -> None:
        self.assertIsNone(registry.find("not-an-operation"))

    def test_list_and_op_names_include_every_operation(self) -> None:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(cli.main(["--list"]), 0)
        listing = stdout.getvalue()
        for name in registry.names():
            self.assertIn(name, listing)
        self.assertIn("installed", listing)

        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(cli.main(["--op-names"]), 0)
        self.assertEqual(stdout.getvalue().splitlines(), registry.names())

    def test_unknown_operation_offers_suggestions(self) -> None:
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = cli.main(["pd2png", "some.pdf"])
        self.assertEqual(code, 1)
        self.assertIn("Did you mean: pdf2png", stderr.getvalue())

    def test_missing_engine_has_exit_code_two(self) -> None:
        engine = "definitely-not-installed-aino-test"
        with self.assertRaises(MissingEngine) as caught:
            engines.require(engine)
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("install with:", str(caught.exception))

    def test_natural_sort_orders_numbers_numerically(self) -> None:
        from aino.util import natural_sorted

        paths = [Path("file10.png"), Path("file2.png"), Path("file1.png")]
        self.assertEqual(
            [path.name for path in natural_sorted(paths)],
            ["file1.png", "file2.png", "file10.png"],
        )

    def test_page_selection_validation(self) -> None:
        from aino.util import normalize_pages, simple_page_range

        self.assertEqual(normalize_pages(" 1-5,7,9-Z "), "1-5,7,9-z")
        self.assertEqual(simple_page_range("3-5"), (3, 5))
        self.assertIsNone(simple_page_range("1,3"))
        with self.assertRaises(Exception):
            normalize_pages("1;rm -rf")

    def test_verbose_flag_is_global(self) -> None:
        self.assertIn("verbose", registry.GLOBAL_FLAGS)


if __name__ == "__main__":
    unittest.main()
