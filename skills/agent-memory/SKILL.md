---
name: agent-memory
description: "At the start of every coding session, load the shared local agent-memory store and use it as working context. When the user says remember this, or a durable decision, preference, gotcha, fact, or project context is settled, write it to that store. Use this so Cursor, Claude Code, Codex, and Gemini share one local memory and do not start from zero."
---

# agent-memory

**name:** agent-memory
**description:** At the start of every coding session, load the shared local agent-memory store and use it as working context. When the user says remember this, or a durable decision, preference, gotcha, fact, or project context is settled, write it to that store. Use this so Cursor, Claude Code, Codex, and Gemini share one local memory and do not start from zero.

## Purpose

One local memory for every coding agent on this machine. The store lives under `~/.agent-memory` (Windows: `%USERPROFILE%\.agent-memory`). SQLite is what queries read. `memory.jsonl` is an append-only audit log. Remote sync is off unless the user sets `remoteSync` to true, and even then the client is not implemented and sends nothing.

## When to use

- At the start of a session, before editing or answering from a cold start.
- When the user says "remember this", "save this", or similar.
- When a durable decision, preference, gotcha, fact, or project context has been settled and would be useful next session.

Do not write transient chatter, secrets, tokens, credentials, or customer data.

## Commands

Prefer, in order: `agent-memory` on `PATH`, `~/.agent-memory/agent-memory`, then `python3 -m agent_memory` from a clone of this repo (or with `PYTHONPATH` pointing at the clone).

Pass `--agent cursor`, `--agent claude`, `--agent codex`, or `--agent gemini` so the row records who wrote it. Pass `--project <tag>` when the repo name is ambiguous. Use `--global` for preferences that apply to every project.

### Session start

```bash
agent-memory session-start --agent cursor
```

Read the output as working context. Do not paste the whole dump back to the user unless they ask. Mention a memory only when it changes a decision.

The command returns active memories for the detected project plus the `global` project. Flagged near-duplicates stay out of this view.

### Remember

```bash
agent-memory remember --type decision --agent cursor "Use SQLite for the local store; JSONL is the audit log."
agent-memory remember --type preference --global --agent cursor "Prefer stdlib over new dependencies."
```

`--type` is one of `decision`, `preference`, `gotcha`, `fact`, `context`.

On write, a near-duplicate in the same project and type is merged (no second row) or flagged (new row marked as a possible duplicate). Do not retry a merged write. Tell the user when the result is `flagged` so they can keep or drop the extra wording. Pass `--force` only when they want a second row anyway.

### Recall

```bash
agent-memory recall --type gotcha --query "sqlite" --since 30d --limit 20
```

Filters: `--project`, `--type`, `--query` (every word must match), `--since` (`7d`, `12h`, `2w`, or ISO-8601), `--limit`. `--include-flagged` shows near-duplicate flags. `--all-projects` drops the project filter.

### Forget

```bash
agent-memory forget --id am_0123456789ab
```

This hides the row from recall. It does not scrub the JSONL audit line.

## Store

| Path | Role |
| --- | --- |
| `~/.agent-memory/memory.sqlite` | Source of truth |
| `~/.agent-memory/memory.jsonl` | Append-only audit log |
| `~/.agent-memory/config.json` | `remoteSync` (default false) and optional `remoteUrl` |

Override the directory with `--home` or `AGENT_MEMORY_HOME`. Override project detection with `--project` or `AGENT_MEMORY_PROJECT`.

Project detection order: `--project` or `--global`, then `AGENT_MEMORY_PROJECT`, then the git root directory name, then the current directory name.

## Remote sync

Do not turn on remote sync. Do not run `agent-memory sync` expecting an upload. With the default config it prints that sync is off and sends nothing. If the user has set `remoteSync` to true, the command still sends nothing and exits with an error because no client is implemented.

Do not copy `~/.agent-memory` into a git repo.

## Adapters

- **Cursor:** the plugin rule is always applied and a `sessionStart` hook injects the same context. Still run `session-start` if the hook output is missing. The hook is fire-and-forget, so the command is the reliable read.
- **Claude Code:** run `session-start` at the beginning of a session. Plugin install loads this skill; it does not enable cloud sync.
- **Codex:** run `session-start` before other work. Put this skill on the project or user skills path, or follow the `AGENTS.md` pointer in `INSTALL.md`.
- **Gemini CLI:** there is no marketplace plugin. Use `~/.gemini/skills/agent-memory/SKILL.md` (or `.gemini/skills/agent-memory/`). A `GEMINI.md` pointer is in `integrations/GEMINI.md`.
- **Other agents:** same CLI. If you cannot run a shell command, say so and ask the user to run `session-start` locally. Do not invent memories.

## Anti-patterns

- Do not start from an empty context when the store is available.
- Do not save secrets or raw credentials.
- Do not create a second memory store under the project directory.
- Do not enable remote sync, add a sync URL, or claim data was uploaded.
- Do not treat a flagged near-duplicate as a new fact without saying it overlaps an existing row.
