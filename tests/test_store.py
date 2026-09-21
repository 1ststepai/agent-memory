"""Store, query, and dedup tests."""

from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent_memory.dedup import classify_duplicate  # noqa: E402
from agent_memory.paths import home_from_environ, isoformat, parse_since  # noqa: E402
from agent_memory.store import Store  # noqa: E402


class DedupTests(unittest.TestCase):
    def test_exact_and_punctuation_merge(self) -> None:
        self.assertEqual(
            classify_duplicate("Use ruff for linting.", "Use ruff for linting"),
            "merge",
        )

    def test_near_exact_merge(self) -> None:
        self.assertEqual(
            classify_duplicate(
                "Prefer SQLite for local storage",
                "Prefer SQLite for the local storage",
            ),
            "merge",
        )

    def test_extra_detail_is_flagged(self) -> None:
        self.assertEqual(
            classify_duplicate(
                "Auth tokens expire after 15 minutes",
                "Auth tokens expire after 15 minutes in staging only",
            ),
            "flag",
        )

    def test_unrelated_is_new(self) -> None:
        self.assertIsNone(
            classify_duplicate("Use ruff for linting", "Database is Postgres 16")
        )


class PathTests(unittest.TestCase):
    def test_windows_home(self) -> None:
        path = home_from_environ({"USERPROFILE": r"C:\Users\evan"}, "nt")
        self.assertEqual(path, Path(r"C:\Users\evan") / ".agent-memory")

    def test_override_wins(self) -> None:
        path = home_from_environ({"AGENT_MEMORY_HOME": "/tmp/mem", "HOME": "/home/evan"}, "posix")
        self.assertEqual(path, Path("/tmp/mem"))

    def test_unix_home(self) -> None:
        path = home_from_environ({"HOME": "/home/evan"}, "posix")
        self.assertEqual(path, Path("/home/evan/.agent-memory"))

    def test_parse_since_days(self) -> None:
        now = datetime(2026, 9, 21, tzinfo=timezone.utc)
        self.assertEqual(parse_since("1d", now=now), "2026-09-20T00:00:00Z")
        self.assertEqual(parse_since("2w", now=now), isoformat(now - timedelta(weeks=2)))


class StoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_round_trip(self) -> None:
        written = self.store.remember(
            body="Use SQLite for the local store.",
            type="decision",
            project="demo",
            source_agent="cursor",
        )
        self.assertEqual(written.action, "created")
        loaded = self.store.get(written.memory.id)
        self.assertIsNotNone(loaded)
        assert loaded is not None
        self.assertEqual(loaded.body, "Use SQLite for the local store.")
        self.assertEqual(loaded.type, "decision")
        self.assertEqual(loaded.project, "demo")
        self.assertEqual(loaded.source_agent, "cursor")
        self.assertEqual(loaded.status, "active")
        lines = [json.loads(line) for line in self.store.log_path.read_text().splitlines() if line]
        self.assertEqual(lines[-1]["op"], "created")
        self.assertEqual(lines[-1]["body"], written.memory.body)

    def test_query_filters(self) -> None:
        self.store.remember(body="Use ruff for linting", type="preference", project="demo", source_agent="claude")
        self.store.remember(body="Database is Postgres 16", type="fact", project="demo", source_agent="codex")
        self.store.remember(body="Use ruff in the other repo", type="preference", project="other", source_agent="gemini")
        by_type = self.store.query(project="demo", type="fact")
        self.assertEqual([item.body for item in by_type], ["Database is Postgres 16"])
        by_keyword = self.store.query(project="demo", keyword="RUFF")
        self.assertEqual(len(by_keyword), 1)
        self.assertIn("ruff", by_keyword[0].body)
        future = isoformat(datetime.now(timezone.utc) + timedelta(days=1))
        self.assertEqual(self.store.query(project="demo", since=future), [])
        recent = self.store.query(project="demo", since=parse_since("1d"))
        self.assertEqual(len(recent), 2)

    def test_dedup_merge_flag_and_scope(self) -> None:
        first = self.store.remember(
            body="Use ruff for linting",
            type="preference",
            project="demo",
            source_agent="cursor",
        )
        merged = self.store.remember(
            body="Use ruff for linting.",
            type="preference",
            project="demo",
            source_agent="claude",
        )
        self.assertEqual(merged.action, "merged")
        self.assertEqual(merged.memory.id, first.memory.id)
        self.assertEqual(len(self.store.query(project="demo")), 1)

        flagged = self.store.remember(
            body="Auth tokens expire after 15 minutes in staging only",
            type="gotcha",
            project="demo",
            source_agent="codex",
        )
        self.store.remember(
            body="Auth tokens expire after 15 minutes",
            type="gotcha",
            project="demo",
            source_agent="cursor",
        )
        # Order above created the longer one first, so the shorter follow-up is flagged.
        follow = self.store.remember(
            body="Auth tokens expire after 15 minutes",
            type="gotcha",
            project="demo",
            source_agent="cursor",
            force=True,
        )
        self.assertEqual(follow.action, "created")
        again = self.store.remember(
            body="Auth tokens expire after 15 minutes.",
            type="gotcha",
            project="demo",
            source_agent="cursor",
        )
        self.assertEqual(again.action, "merged")

        related = self.store.remember(
            body="Auth tokens expire after 15 minutes in staging only",
            type="gotcha",
            project="demo",
            source_agent="gemini",
        )
        # The longer text already exists, so this exact text merges into it.
        self.assertEqual(related.action, "merged")
        self.assertEqual(related.memory.id, flagged.memory.id)

        other_project = self.store.remember(
            body="Use ruff for linting",
            type="preference",
            project="other",
            source_agent="cursor",
        )
        self.assertEqual(other_project.action, "created")
        other_type = self.store.remember(
            body="Use ruff for linting",
            type="fact",
            project="demo",
            source_agent="cursor",
        )
        self.assertEqual(other_type.action, "created")

    def test_flag_hides_from_default_recall(self) -> None:
        self.store.remember(
            body="Auth tokens expire after 15 minutes",
            type="gotcha",
            project="demo",
            source_agent="user",
        )
        flagged = self.store.remember(
            body="Auth tokens expire after 15 minutes in staging only",
            type="gotcha",
            project="demo",
            source_agent="user",
        )
        self.assertEqual(flagged.action, "flagged")
        visible = self.store.query(project="demo", type="gotcha")
        self.assertEqual(len(visible), 1)
        included = self.store.query(project="demo", type="gotcha", include_flagged=True)
        self.assertEqual(len(included), 2)

    def test_session_start_scope_and_forget(self) -> None:
        self.store.remember(body="Project uses tabs", type="preference", project="demo", source_agent="cursor")
        self.store.remember(body="User prefers Python", type="preference", project="global", source_agent="user")
        self.store.remember(body="Other repo fact", type="fact", project="other", source_agent="codex")
        entries = self.store.query(project="demo", include_global=True)
        projects = {item.project for item in entries}
        self.assertEqual(projects, {"demo", "global"})
        forgotten = entries[0]
        self.assertIsNotNone(self.store.forget(forgotten.id))
        again = self.store.query(project="demo", include_global=True)
        self.assertNotIn(forgotten.id, {item.id for item in again})
        self.assertIsNone(self.store.forget(forgotten.id))

    def test_sync_off_by_default_and_enabled_sends_nothing(self) -> None:
        code, message = self.store.sync()
        self.assertEqual(code, 0)
        self.assertIn("Nothing was sent", message)
        self.assertFalse(self.store.read_config()["remoteSync"])
        self.store.write_config({"remoteSync": True, "remoteUrl": "https://example.invalid/sync"})
        code, message = self.store.sync()
        self.assertEqual(code, 2)
        self.assertIn("Nothing was sent", message)
        # A non-boolean truthy value must not count as opt-in.
        self.store.config_path.write_text('{"remoteSync": "true"}\n', encoding="utf-8")
        self.assertFalse(self.store.read_config()["remoteSync"])

    def test_permissions_on_posix(self) -> None:
        if os.name == "nt":
            self.skipTest("POSIX modes")
        self.store.remember(body="local only", type="fact", project="demo", source_agent="user")
        self.assertEqual(stat.S_IMODE(self.store.home.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.store.db_path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.store.log_path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.store.config_path.stat().st_mode), 0o600)

    def test_init_does_not_reset_opt_in(self) -> None:
        self.store.write_config({"remoteSync": True, "remoteUrl": None})
        self.store.ensure()
        self.assertTrue(self.store.read_config()["remoteSync"])


if __name__ == "__main__":
    unittest.main()
