"""Store location, field checks, and project detection. Stdlib only."""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from pathlib import Path

TYPES = ("decision", "preference", "gotcha", "fact", "context")
GLOBAL_PROJECT = "global"
_AGENT_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
_SINCE_RE = re.compile(r"(\d+)([dhw])")


def home_from_environ(environ: Mapping[str, str], platform_name: str) -> Path:
    """Resolve the store directory.

    ``AGENT_MEMORY_HOME`` wins. Otherwise Windows uses
    ``%USERPROFILE%\\.agent-memory`` and Unix uses ``~/.agent-memory``.
    """
    override = environ.get("AGENT_MEMORY_HOME")
    if override:
        return Path(override).expanduser()
    if platform_name == "nt":
        base = environ.get("USERPROFILE") or str(Path.home())
        return Path(base) / ".agent-memory"
    base = environ.get("HOME") or str(Path.home())
    return Path(base) / ".agent-memory"


def default_home() -> Path:
    return home_from_environ(os.environ, os.name)


def resolve_home(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).expanduser()
    return default_home()


def clean_project(value: str) -> str:
    value = value.strip()
    if not value or len(value) > 128 or any(ch in value for ch in "\n\r\t"):
        raise ValueError("project tag must be 1–128 characters without line breaks")
    return value


def clean_type(value: str) -> str:
    value = value.strip().lower()
    if value not in TYPES:
        raise ValueError("type must be one of: " + ", ".join(TYPES))
    return value


def clean_agent(value: str | None) -> str:
    text = (value or "unknown").strip().lower()
    if not text:
        return "unknown"
    if not _AGENT_RE.fullmatch(text):
        raise ValueError("source agent must be a short token (letters, digits, ., _, -)")
    return text


def clean_body(value: str, limit: int = 8000) -> str:
    text = value.strip()
    if not text:
        raise ValueError("body is empty")
    if len(text) > limit:
        raise ValueError(f"body exceeds {limit} characters")
    return text


def isoformat(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def utc_now() -> str:
    return isoformat(datetime.now(timezone.utc))


def parse_since(value: str, now: datetime | None = None) -> str:
    """Parse ``7d`` / ``12h`` / ``2w`` or an ISO-8601 timestamp into UTC ``Z`` form."""
    raw = value.strip()
    if not raw:
        raise ValueError("since is empty")
    now = now or datetime.now(timezone.utc)
    match = _SINCE_RE.fullmatch(raw.lower())
    if match:
        count = int(match.group(1))
        unit = match.group(2)
        delta = {"h": timedelta(hours=count), "d": timedelta(days=count), "w": timedelta(weeks=count)}[unit]
        return isoformat(now - delta)
    text = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError("since must be Nd, Nh, Nw, or an ISO-8601 date") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return isoformat(parsed.astimezone(timezone.utc))


def detect_project(explicit: str | None = None, cwd: Path | None = None) -> str:
    """Project tag: flag, then ``AGENT_MEMORY_PROJECT``, then git root name, then directory name."""
    if explicit and explicit.strip():
        return clean_project(explicit)
    env = os.environ.get("AGENT_MEMORY_PROJECT")
    if env and env.strip():
        return clean_project(env)
    base = cwd or Path.cwd()
    try:
        out = subprocess.run(
            ["git", "-C", str(base), "rev-parse", "--show-toplevel"],
            check=False,
            capture_output=True,
            text=True,
            timeout=2,
        )
        if out.returncode == 0 and out.stdout.strip():
            return clean_project(Path(out.stdout.strip()).name)
    except (OSError, subprocess.TimeoutExpired):
        pass
    return clean_project(base.name.strip() or GLOBAL_PROJECT)
