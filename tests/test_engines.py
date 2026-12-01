"""Tests for Python-engine discovery and interpreter fallbacks."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aino import engines
from aino.util import MissingEngine


class EngineDetectionTests(unittest.TestCase):
    def setUp(self) -> None:
        engines._probe_module.cache_clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def fake_python(self, name: str, exit_code: int) -> str:
        path = self.root / name
        path.write_text(f"#!/bin/sh\nexit {exit_code}\n", encoding="utf-8")
        path.chmod(0o755)
        return str(path)

    def test_override_interpreter_is_first_candidate(self) -> None:
        override = self.fake_python("python-override", 0)
        with patch.dict(os.environ, {"AINO_PDF2DOCX_PYTHON": override}):
            self.assertEqual(engines.candidate_interpreters()[0], override)
            self.assertEqual(
                engines.pdf2docx_command(), (override, "-m", "pdf2docx")
            )

    def test_failing_override_falls_back_to_cli(self) -> None:
        override = self.fake_python("python-broken", 1)
        with (
            patch.dict(os.environ, {"AINO_PDF2DOCX_PYTHON": override}, clear=False),
            patch.object(engines.shutil, "which", return_value="/usr/bin/pdf2docx"),
        ):
            self.assertEqual(engines.pdf2docx_command(), ("/usr/bin/pdf2docx",))

    def test_no_engine_returns_none(self) -> None:
        override = self.fake_python("python-none", 1)
        with (
            patch.dict(os.environ, {"AINO_PDF2DOCX_PYTHON": override}, clear=False),
            patch.object(engines.shutil, "which", return_value=None),
        ):
            self.assertIsNone(engines.pdf2docx_command())
            self.assertFalse(engines.installed("pdf2docx"))
            with self.assertRaises(MissingEngine):
                engines.require_module("pdf2docx")

    def test_module_command_uses_working_interpreter(self) -> None:
        override = self.fake_python("python-ok", 0)
        with patch.dict(os.environ, {"AINO_PYTHON": override}):
            self.assertEqual(
                engines.require_module("pdf2docx"), (override, "-m", "pdf2docx")
            )

    def test_probe_cache_is_keyed_by_environment(self) -> None:
        good = self.fake_python("python-good", 0)
        bad = self.fake_python("python-bad", 1)
        with patch.dict(os.environ, {"AINO_PDF2DOCX_PYTHON": bad}):
            self.assertIsNone(engines.module_interpreter("pdf2docx"))
        with patch.dict(os.environ, {"AINO_PDF2DOCX_PYTHON": good}):
            self.assertEqual(engines.module_interpreter("pdf2docx"), good)


if __name__ == "__main__":
    unittest.main()
