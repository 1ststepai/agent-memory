# agent-memory

[![MIT License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Shared local memory for Cursor, Claude Code, Codex, Gemini, and any other coding agent that can run a command or load a skill. Agents read and write one store on the machine, so a new session does not start from zero.

The default is free and local: SQLite plus a JSONL audit log under `~/.agent-memory` (Windows: `%USERPROFILE%\.agent-memory`). Remote sync is **off**. The sync command is a stub and does not send data.

## Install

Start with [INSTALL.md](INSTALL.md). It covers plugin install, the apply script, Windows and macOS/Linux paths, Cursor, Claude Code, Codex, and Gemini.

The canonical skill is [`skills/agent-memory/SKILL.md`](skills/agent-memory/SKILL.md). The root [`SKILL.md`](SKILL.md) is the same file for discovery. Host manifests point at that skill; they do not ship a second copy.

```bash
./scripts/apply.sh
# Windows: .\scripts\apply.ps1
```

Apply copies the skill into the user skill directories, installs a Cursor always-apply rule, and puts the CLI at `~/.agent-memory/agent-memory`. It does not turn on remote sync.

### Plugin install

These commands use this GitHub repo. They are not official Cursor Marketplace or Anthropic catalog listings.

```text
# Claude Code
/plugin marketplace add 1ststepai/agent-memory
/plugin install agent-memory@agent-memory
/reload-plugins
```

```bash
# Codex
codex plugin marketplace add 1ststepai/agent-memory
codex plugin add agent-memory@agent-memory
```

**Cursor (Teams / Enterprise):** Dashboard → Plugins & MCPs → Import from Repo → `https://github.com/1ststepai/agent-memory`, then Customize → Plugins → install agent-memory. The Cursor plugin includes an always-apply rule and a `sessionStart` hook. Individuals can copy the clone into `~/.cursor/plugins/local/agent-memory` or use the apply script.

**Gemini CLI** has no plugin manifest here. Apply installs `~/.gemini/skills/agent-memory/SKILL.md`. See [integrations/GEMINI.md](integrations/GEMINI.md) for a `GEMINI.md` pointer so memories load at session start.

## What you can store

| Field | Values |
| --- | --- |
| `type` | `decision`, `preference`, `gotcha`, `fact`, `context` |
| `project` | Repo name, or `global` for every project |
| `source_agent` | `cursor`, `claude`, `codex`, `gemini`, `user`, or another short token |
| `body` | Free text, up to 8000 characters |
| timestamps | UTC `created_at` and `updated_at` |

Query by project, type, keyword, and recency (`--since 7d`).

On write, the same project and type are checked for near-duplicates. Exact or near-exact text updates the existing row (`merged`). Related text with extra detail is stored as `flagged` and hidden from the default session view, so it does not add noise and does not silently drop the new wording.

## CLI

No third-party packages. Python 3.9+ standard library only.

```bash
python3 -m agent_memory remember --type decision --agent cursor \
  "Use SQLite for the local store; JSONL is the audit log."

python3 -m agent_memory session-start --agent cursor

python3 -m agent_memory recall --type gotcha --query sqlite --since 30d
```

After apply:

```bash
~/.agent-memory/agent-memory session-start
```

`session-start` prints active memories for the detected project plus `global`. The skill tells each agent to run that at session start and to run `remember` when you say "remember this".

Project detection: `--project` or `--global`, then `AGENT_MEMORY_PROJECT`, then the git root directory name, then the current directory name.

`agent-memory sync` prints that remote sync is off and sends nothing. Setting `"remoteSync": true` in `config.json` is the only opt-in, and the client is still not implemented.

## How you'll know it works

1. `./scripts/apply.sh`
2. Remember a fact (command above).
3. Start a **new** chat in Cursor, Claude Code, Codex, or Gemini.
4. The agent should run `session-start` (Cursor also injects the hook output) and use the fact without you pasting it.
5. Say "remember this: …" and recall the new row.

## Honest scope

This is a local notebook with a dedup heuristic (`difflib` plus token overlap), not embeddings and not a hosted memory product. Session auto-load depends on the host honoring the skill, the Cursor rule, or the Cursor hook. There is no single hook API that covers every agent. Gemini needs the skill plus an optional `GEMINI.md` line.

## Repository layout

```text
README.md
INSTALL.md
SECURITY.md
LICENSE
SKILL.md                              # same body as the canonical skill
skills/agent-memory/SKILL.md          # canonical skill
rules/agent-memory.mdc                # Cursor always-apply rule
hooks/cursor-hooks.json               # Cursor sessionStart hook
scripts/session-start-hook.py
scripts/apply.sh / apply.ps1
scripts/validate-plugins.py
agent_memory/                         # stdlib CLI and store
plugin.json                           # Agent Plugins manifest
.cursor-plugin/                       # Cursor plugin + marketplace
.claude-plugin/                       # Claude Code plugin + marketplace
.codex-plugin/plugin.json
.agents/plugins/marketplace.json      # Codex repo marketplace
integrations/                         # Cursor, Claude, Codex, Gemini
tests/
```

## Tests

```bash
python3 -m unittest discover -s tests -v
python3 scripts/validate-plugins.py
```

## Remaining gaps

- Remote sync is documented and stubbed. It is off by default and never sends data.
- JSONL is an audit log. Deleting `memory.sqlite` does not rebuild it from the log.
- Dedup is a heuristic. It will miss paraphrases and can flag text that merely shares a long prefix.
- Forget hides a row from recall. It does not scrub the JSONL line.
- No encryption beyond directory permissions (`0700` / `0600` on Unix).
- Gemini has a skill and docs, not a first-class marketplace plugin.
- Claude Code and Codex auto-load by skill (and optional `CLAUDE.md` / `AGENTS.md`). They do not ship the Cursor session hook.

## License

MIT. See [LICENSE](LICENSE).
