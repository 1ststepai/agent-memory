# Claude Code integration

See [`../INSTALL.md`](../INSTALL.md) for the full install.

## Install

In a Claude Code session:

```text
/plugin marketplace add 1ststepai/agent-memory
/plugin install agent-memory@agent-memory
/reload-plugins
```

Or copy the skill to `.claude/skills/agent-memory/SKILL.md` (project) or `~/.claude/skills/agent-memory/SKILL.md` (user). `./scripts/apply.sh` does the user copy.

Claude Code does not get the Cursor session hook. The skill is the contract: run `agent-memory session-start --agent claude` at the start of a session. Optional `CLAUDE.md` pointer:

```md
@.claude/skills/agent-memory/SKILL.md
```

## Verify

Start a new session, ask what this project decided last time, and confirm the agent runs `session-start` before answering from scratch. "Remember this" should call `remember`.
