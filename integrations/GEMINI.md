# Gemini CLI

Gemini CLI has skills, not a Cursor-style plugin marketplace entry in this repo. Use the same `SKILL.md` as the other hosts.

## Install

User skill (preferred):

| OS | Path |
| --- | --- |
| macOS/Linux | `~/.gemini/skills/agent-memory/SKILL.md` |
| Windows | `%USERPROFILE%\.gemini\skills\agent-memory\SKILL.md` |

`./scripts/apply.sh` and `.\scripts\apply.ps1` copy the skill there. Workspace alternative: `.gemini/skills/agent-memory/SKILL.md`. Gemini also reads the `.agents/skills/` alias.

Workspace skills load only in a trusted folder. User skills under `~/.gemini/skills/` do not depend on that trust flag.

## Session start

Skills are on-demand. To load memories at the start of every Gemini session, add a short pointer to `~/.gemini/GEMINI.md` (global) or the project's `GEMINI.md`:

```md
## agent-memory

At the start of a session, run `~/.agent-memory/agent-memory session-start --agent gemini` and use the output as working context. When I say "remember this", or a durable decision, preference, gotcha, fact, or context is settled, run `remember`. The store is local. Do not enable remote sync.
```

Apply does not edit `GEMINI.md` for you.

## Verify

Start a new Gemini CLI session and ask it to recall project memory. It should run `session-start` and, after you say "remember this", write with `--agent gemini`. Confirm a row with:

```bash
~/.agent-memory/agent-memory recall --type fact --since 1d
```
