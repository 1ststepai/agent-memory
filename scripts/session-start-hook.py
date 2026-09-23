#!/usr/bin/env python3
"""Cursor sessionStart hook. Injects local memories. Never blocks the session."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> int:
    if not sys.stdin.isatty():
        try:
            sys.stdin.read()
        except OSError:
            pass
    text = ""
    try:
        from agent_memory.paths import detect_project, resolve_home
        from agent_memory.store import Store

        project_dir = os.environ.get("CURSOR_PROJECT_DIR") or os.environ.get("CLAUDE_PROJECT_DIR")
        project = detect_project(None, Path(project_dir) if project_dir else None)
        store = Store(resolve_home(None))
        entries = store.query(project=project, limit=15, include_global=True)
        text = store.format_session(entries, project, truncate=500)
    except Exception as exc:  # noqa: BLE001 — a hook failure must not break the session
        text = f"agent-memory session context unavailable ({exc.__class__.__name__})"
    json.dump({"additional_context": text}, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
