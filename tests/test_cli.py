"""CLI and session-start hook tests."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent_memory.cli import main  # noqa: E402


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(["--home", self.home, *argv])
        return code, stdout.getvalue(), stderr.getvalue()

    def test_remember_recall_round_trip(self) -> None:
        code, out, err = self.run_cli(
            ["--json", "remember", "--type", "fact", "--project", "demo", "--agent", "cursor", "Ports start at 8000"]
        )
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["action"], "created")
        code, out, err = self.run_cli(["--json", "recall", "--project", "demo", "--query", "ports", "--type", "fact"])
        self.assertEqual(code, 0, err)
        rows = json.loads(out)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], payload["memory"]["id"])
        self.assertEqual(rows[0]["source_agent"], "cursor")

    def test_session_start_and_module(self) -> None:
        self.run_cli(["remember", "--type", "context", "--project", "demo", "--agent", "claude", "API lives in services/api"])
        code, out, err = self.run_cli(["session-start", "--project", "demo", "--agent", "claude"])
        self.assertEqual(code, 0, err)
        self.assertIn("project: demo", out)
        self.assertIn("API lives in services/api", out)
        self.assertIn("remote sync: off", out)
        completed = subprocess.run(
            [sys.executable, "-m", "agent_memory", "--home", self.home, "--json", "recall", "--project", "demo"],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(len(json.loads(completed.stdout)), 1)

    def test_bad_type(self) -> None:
        code, _out, err = self.run_cli(["remember", "--type", "nope", "--project", "demo", "hello"])
        self.assertEqual(code, 2)
        self.assertIn("type", err)

    def test_hook_injects_context(self) -> None:
        self.run_cli(
            ["remember", "--type", "gotcha", "--project", "hookdemo", "--agent", "cursor", "Migrations are not reversible"]
        )
        env = os.environ.copy()
        env["AGENT_MEMORY_HOME"] = self.home
        env["AGENT_MEMORY_PROJECT"] = "hookdemo"
        completed = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "session-start-hook.py")],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
            input="{}",
            env=env,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertIn("Migrations are not reversible", payload["additional_context"])
        self.assertIn("hookdemo", payload["additional_context"])


if __name__ == "__main__":
    unittest.main()
