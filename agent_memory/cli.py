"""CLI for the shared local memory store."""

from __future__ import annotations

import argparse
import json
import sys

from agent_memory import __version__
from agent_memory.paths import GLOBAL_PROJECT, detect_project, parse_since, resolve_home
from agent_memory.store import Memory, Store, WriteResult


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-memory",
        description="Shared local memory for coding agents. Nothing is sent over the network.",
    )
    parser.add_argument("--version", action="version", version=f"agent-memory {__version__}")
    parser.add_argument("--home", help="Store directory. Default: ~/.agent-memory or AGENT_MEMORY_HOME")
    parser.add_argument("--json", action="store_true", help="Print JSON")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="Create the local store and default config (remote sync off)")
    sub.add_parser("path", help="Print store paths")

    remember = sub.add_parser("remember", help="Save a memory (near-duplicates merge or flag)")
    remember.add_argument("--type", required=True, help="decision, preference, gotcha, fact, or context")
    remember.add_argument("--project", help="Project tag. Default: git root name, else directory name")
    remember.add_argument("--global", dest="global_", action="store_true", help="Store under the global project")
    remember.add_argument("--agent", default="unknown", help="Source agent: cursor, claude, codex, gemini, user")
    remember.add_argument("--force", action="store_true", help="Insert even if a near-duplicate exists")
    remember.add_argument("body", nargs="+", help="Free-text memory")

    recall = sub.add_parser("recall", help="Query memories")
    _add_query_flags(recall, limit=20)
    recall.add_argument("--all-projects", action="store_true", help="Do not filter by project")

    session = sub.add_parser("session-start", help="Print active memories for this project plus global")
    session.add_argument("--project", help="Project tag. Default: git root name, else directory name")
    session.add_argument("--agent", default="unknown", help="Recorded in the header only")
    session.add_argument("--limit", type=int, default=15)

    show = sub.add_parser("show", help="Show one memory by id")
    show.add_argument("--id", required=True)

    forget = sub.add_parser("forget", help="Hide a memory from recall")
    forget.add_argument("--id", required=True)

    sub.add_parser("sync", help="Show remote sync state. Does not send data")
    return parser


def _add_query_flags(parser: argparse.ArgumentParser, limit: int) -> None:
    parser.add_argument("--project", help="Project tag. Default: detected project")
    parser.add_argument("--type", help="Filter by type")
    parser.add_argument("--query", "-q", help="Keyword search (all terms must match)")
    parser.add_argument("--since", help="Recency lower bound: 7d, 12h, 2w, or ISO-8601")
    parser.add_argument("--limit", type=int, default=limit)
    parser.add_argument("--include-flagged", action="store_true", help="Include near-duplicate flags")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code
        return int(code) if isinstance(code, int) else 1
    try:
        return _dispatch(args)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def _dispatch(args: argparse.Namespace) -> int:
    store = Store(resolve_home(args.home))
    if args.cmd == "init":
        store.ensure()
        print(store.home)
        return 0
    if args.cmd == "path":
        return _path(store, args.json)
    if args.cmd == "remember":
        return _remember(store, args)
    if args.cmd == "recall":
        return _recall(store, args)
    if args.cmd == "session-start":
        return _session(store, args)
    if args.cmd == "show":
        return _show(store, args)
    if args.cmd == "forget":
        return _forget(store, args)
    if args.cmd == "sync":
        code, message = store.sync()
        print(message)
        return code
    print(f"error: unknown command {args.cmd}", file=sys.stderr)
    return 2


def _project(args: argparse.Namespace) -> str:
    if getattr(args, "global_", False) and getattr(args, "project", None):
        raise ValueError("use either --global or --project")
    if getattr(args, "global_", False):
        return GLOBAL_PROJECT
    return detect_project(getattr(args, "project", None))


def _remember(store: Store, args: argparse.Namespace) -> int:
    result = store.remember(
        body=" ".join(args.body),
        type=args.type,
        project=_project(args),
        source_agent=args.agent,
        force=args.force,
    )
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False))
    else:
        _print_write(result)
    return 0


def _print_write(result: WriteResult) -> None:
    memory = result.memory
    if result.action == "created":
        print(f"created {memory.id}")
    elif result.action == "merged":
        print(f"merged into {memory.id}")
    else:
        print(f"flagged {memory.id} (possible duplicate of {result.matched_id})")
    print(f"  [{memory.type}] {memory.project}: {memory.body}")


def _recall(store: Store, args: argparse.Namespace) -> int:
    project = None if args.all_projects else _project(args)
    entries = store.query(
        project=project,
        type=args.type,
        keyword=args.query,
        since=parse_since(args.since) if args.since else None,
        limit=args.limit,
        include_flagged=args.include_flagged,
    )
    _emit(entries, args.json)
    return 0


def _session(store: Store, args: argparse.Namespace) -> int:
    project = _project(args)
    entries = store.query(project=project, limit=args.limit, include_global=True)
    if args.json:
        print(
            json.dumps(
                {"project": project, "agent": args.agent, "memories": [item.to_dict() for item in entries]},
                ensure_ascii=False,
            )
        )
    else:
        print(store.format_session(entries, project))
    return 0


def _show(store: Store, args: argparse.Namespace) -> int:
    memory = store.get(args.id)
    if memory is None:
        print(f"error: no memory with id {args.id}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(memory.to_dict(), ensure_ascii=False))
    else:
        _emit([memory], False)
    return 0


def _forget(store: Store, args: argparse.Namespace) -> int:
    memory = store.forget(args.id)
    if memory is None:
        print(f"error: no memory with id {args.id}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(memory.to_dict(), ensure_ascii=False))
    else:
        print(f"forgot {memory.id}")
    return 0


def _path(store: Store, as_json: bool) -> int:
    store.ensure()
    payload = {
        "home": str(store.home),
        "sqlite": str(store.db_path),
        "jsonl": str(store.log_path),
        "config": str(store.config_path),
        "remoteSync": store.read_config()["remoteSync"],
    }
    if as_json:
        print(json.dumps(payload))
    else:
        for key, value in payload.items():
            print(f"{key}: {value}")
    return 0


def _emit(entries: list[Memory], as_json: bool) -> None:
    if as_json:
        print(json.dumps([item.to_dict() for item in entries], ensure_ascii=False))
        return
    if not entries:
        print("(no memories)")
        return
    for item in entries:
        note = ""
        if item.status == "flagged" and item.duplicate_of:
            note = f"  (possible duplicate of {item.duplicate_of})"
        print(
            f"{item.id}  {item.type}  {item.updated_at}  {item.source_agent}  [{item.project}]{note}"
        )
        print(f"  {item.body}")
