# Cursor integration

See [`../INSTALL.md`](../INSTALL.md) for the full install.

## Install

**Plugin (Teams / Enterprise):** Dashboard → Plugins & MCPs → Import from Repo → `https://github.com/1ststepai/agent-memory`, then Customize → Plugins → install agent-memory. Local fallback: copy this clone into `~/.cursor/plugins/local/agent-memory`, or run `./scripts/apply.sh`.

The Cursor plugin manifest points at `skills/`, `rules/`, and `hooks/cursor-hooks.json`. The rule is `alwaysApply`. The `sessionStart` hook injects local memories as `additional_context`. The hook is fire-and-forget, so the skill also tells the agent to run `agent-memory session-start` when that context is missing.

## Verify

Start a new Agent chat. The agent should load memories before editing. Say "remember this: we use SQLite for local state" and confirm a new row:

```bash
agent-memory recall --since 1d
```

Remote sync stays off.
