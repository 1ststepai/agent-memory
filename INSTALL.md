# Install agent-memory

One local store for Cursor, Claude Code, Codex, Gemini, and any agent that can run the CLI or load the skill. Install the plugin when the host has a marketplace, or run the apply script. Neither path enables remote sync.

The canonical skill is [`skills/agent-memory/SKILL.md`](skills/agent-memory/SKILL.md). Host manifests point at it. The root [`SKILL.md`](SKILL.md) is the same text.

## Install as a plugin

These steps use **this GitHub repository**. They are not an official Cursor Marketplace or Anthropic catalog listing.

### Cursor

**Teams / Enterprise:** Dashboard → Plugins & MCPs → Add Marketplace → Import from Repo → `https://github.com/1ststepai/agent-memory`. Then Customize → Plugins → install **agent-memory**.

The repo includes `.cursor-plugin/plugin.json` (skills, rules, session hook) and a root `plugin.json` (Agent Plugins). `.cursor-plugin/marketplace.json` is what Teams import.

**Local plugin fallback:** copy this clone into `~/.cursor/plugins/local/agent-memory` (a real directory, not a symlink that points outside that folder), then reload the window.

The plugin's `rules/agent-memory.mdc` is always applied. `hooks/cursor-hooks.json` runs `scripts/session-start-hook.py` on `sessionStart` and injects memories. That hook does not block the session; the skill still says to run the CLI if the hook text is missing.

**Skill-only fallback:** `./scripts/apply.sh`

### Claude Code

```text
/plugin marketplace add 1ststepai/agent-memory
/plugin install agent-memory@agent-memory
/reload-plugins
```

```bash
claude plugin marketplace add 1ststepai/agent-memory
claude plugin install agent-memory@agent-memory
```

The marketplace name is the `name` in `.claude-plugin/marketplace.json` (`agent-memory`). From a clone, `/plugin marketplace add .` also works.

Claude Code loads the skill. It does not load the Cursor hook. Run `agent-memory session-start --agent claude` at session start, or add this to `CLAUDE.md`:

```md
@.claude/skills/agent-memory/SKILL.md
```

### Codex

```bash
codex plugin marketplace add 1ststepai/agent-memory
codex plugin add agent-memory@agent-memory
```

That registers `.agents/plugins/marketplace.json`. The package is a root `plugin.json` plus `.codex-plugin/plugin.json` with `"skills": "./skills/"`.

From a clone:

```bash
codex plugin marketplace add /path/to/agent-memory
codex plugin add agent-memory@agent-memory
```

For `AGENTS.md`, add the pointer in [integrations/CODEX.md](integrations/CODEX.md).

### Gemini CLI

There is no Gemini marketplace manifest. Gemini discovers skills:

| Scope | macOS/Linux | Windows |
| --- | --- | --- |
| User | `~/.gemini/skills/agent-memory/SKILL.md` | `%USERPROFILE%\.gemini\skills\agent-memory\SKILL.md` |
| Project | `.gemini/skills/agent-memory/SKILL.md` | `.gemini\skills\agent-memory\SKILL.md` |

`.agents/skills/agent-memory/` is an alias Gemini also reads. Details and a `GEMINI.md` snippet: [integrations/GEMINI.md](integrations/GEMINI.md).

## Apply script

From a clone:

```bash
./scripts/apply.sh
```

```powershell
.\scripts\apply.ps1
```

This copies the skill to:

| Host | macOS/Linux | Windows |
| --- | --- | --- |
| Cursor | `~/.cursor/skills/agent-memory/SKILL.md` | `%USERPROFILE%\.cursor\skills\agent-memory\SKILL.md` |
| Claude Code | `~/.claude/skills/agent-memory/SKILL.md` | `%USERPROFILE%\.claude\skills\agent-memory\SKILL.md` |
| Codex | `~/.codex/skills/agent-memory/SKILL.md` | `%USERPROFILE%\.codex\skills\agent-memory\SKILL.md` |
| Shared agents path | `~/.agents/skills/agent-memory/SKILL.md` | `%USERPROFILE%\.agents\skills\agent-memory\SKILL.md` |
| Gemini CLI | `~/.gemini/skills/agent-memory/SKILL.md` | `%USERPROFILE%\.gemini\skills\agent-memory\SKILL.md` |

It also copies the Cursor rule to `~/.cursor/rules/agent-memory.mdc` and installs the CLI at `~/.agent-memory/agent-memory` (Windows launcher: `%USERPROFILE%\.agent-memory\agent-memory.cmd`).

The first run creates:

```text
~/.agent-memory/config.json     {"remoteSync": false, "remoteUrl": null}
~/.agent-memory/memory.sqlite
~/.agent-memory/memory.jsonl
```

Apply does not edit `CLAUDE.md` or `GEMINI.md`, and it does not upload anything.

## CLI without apply

From this repo, with Python 3.9+:

```bash
python3 -m agent_memory init
python3 -m agent_memory remember --type preference --agent user "Prefer small diffs."
python3 -m agent_memory session-start
python3 -m agent_memory recall --since 7d
```

`--home` or `AGENT_MEMORY_HOME` points at a different directory. Useful for tests.

## Project skill copy

Cloud and background agents do not see your home directory. Commit the skill in the target repo:

```bash
mkdir -p .cursor/skills/agent-memory .claude/skills/agent-memory .agents/skills/agent-memory .gemini/skills/agent-memory
cp skills/agent-memory/SKILL.md .cursor/skills/agent-memory/SKILL.md
cp skills/agent-memory/SKILL.md .claude/skills/agent-memory/SKILL.md
cp skills/agent-memory/SKILL.md .agents/skills/agent-memory/SKILL.md
cp skills/agent-memory/SKILL.md .gemini/skills/agent-memory/SKILL.md
```

The store is still per machine, under that machine's home directory, unless you set `AGENT_MEMORY_HOME`. A fresh cloud VM starts with an empty store. That is intentional: memories are local, not part of the git checkout.

Optional Cursor rule in the target project: copy `rules/agent-memory.mdc` to `.cursor/rules/agent-memory.mdc`.

## Verify

```bash
~/.agent-memory/agent-memory remember --type fact --project demo --agent user "agent-memory round trip"
~/.agent-memory/agent-memory recall --project demo --query "round trip"
~/.agent-memory/agent-memory sync
```

`sync` should say remote sync is off and that nothing was sent.

Then start a new agent session and ask it to load agent-memory before doing anything else. It should print or use the fact above. Say "remember this: the port is 8000" and recall that row.

## Store layout

| File | Role |
| --- | --- |
| `memory.sqlite` | Rows the CLI queries |
| `memory.jsonl` | One JSON object per write, merge, flag, or forget |
| `config.json` | `remoteSync` (default false) and optional `remoteUrl` |

Unix permissions: directory `0700`, files `0600`.

To opt into the unimplemented sync client, edit `config.json` and set `"remoteSync": true`. The next `sync` still sends nothing and exits 2. There is no `--enable-sync` flag.

## Troubleshooting

### An old chat ignores the skill

Start a new session. Cursor's hook reloads with the plugin; Claude and Codex read skills and `AGENTS.md` at startup.

### The command is not found

Use `~/.agent-memory/agent-memory` or `python3 -m agent_memory` from a clone. Apply does not edit your shell `PATH`.

### Cursor hook shows nothing

Check Customize → Hooks. The script is `scripts/session-start-hook.py` relative to the plugin root. If the hook is late or skipped (cloud agents may defer `sessionStart`), the always-apply rule still tells the agent to run `session-start`.

### Memories from another repo appear

Those are either `global` or the detected project name collided (two checkouts with the same directory name). Pass `--project` or set `AGENT_MEMORY_PROJECT`.

### Cloud agent has an empty store

Expected. Home-directory state is not in git. Commit the skill, not the database.
