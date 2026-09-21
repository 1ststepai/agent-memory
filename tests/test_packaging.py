"""Plugin packaging and apply-script tests."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PackagingTests(unittest.TestCase):
    def test_validate_plugins(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "validate-plugins.py")],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("OK:", completed.stdout)

    def test_apply_installs_skills_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = os.environ.copy()
            env["HOME"] = tmp
            env.pop("AGENT_MEMORY_HOME", None)
            env.pop("AGENT_MEMORY_PROJECT", None)
            completed = subprocess.run(
                ["bash", str(ROOT / "scripts" / "apply.sh")],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            home = Path(tmp)
            for rel in (
                ".cursor/skills/agent-memory/SKILL.md",
                ".claude/skills/agent-memory/SKILL.md",
                ".codex/skills/agent-memory/SKILL.md",
                ".agents/skills/agent-memory/SKILL.md",
                ".gemini/skills/agent-memory/SKILL.md",
                ".cursor/rules/agent-memory.mdc",
            ):
                self.assertTrue((home / rel).is_file(), rel)
            skill = (home / ".cursor/skills/agent-memory/SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(skill.startswith("---\n"))
            self.assertIn("name: agent-memory", skill)
            config = json.loads((home / ".agent-memory" / "config.json").read_text(encoding="utf-8"))
            self.assertIs(config["remoteSync"], False)
            launcher = home / ".agent-memory" / "agent-memory"
            self.assertTrue(os.access(launcher, os.X_OK))
            remembered = subprocess.run(
                [str(launcher), "remember", "--type", "fact", "--project", "apply", "--agent", "user", "installed"],
                check=False,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(remembered.returncode, 0, remembered.stderr)
            self.assertIn("created", remembered.stdout)
            recalled = subprocess.run(
                [str(launcher), "--json", "recall", "--project", "apply", "--query", "installed"],
                check=False,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(recalled.returncode, 0, recalled.stderr)
            rows = json.loads(recalled.stdout)
            self.assertEqual(rows[0]["body"], "installed")
            self.assertTrue((home / ".agent-memory" / "memory.sqlite").is_file())
            self.assertTrue((home / ".agent-memory" / "memory.jsonl").is_file())


if __name__ == "__main__":
    unittest.main()
