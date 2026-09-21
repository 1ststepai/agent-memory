# Codex integration

See [`../INSTALL.md`](../INSTALL.md) for the full install.

## Install

```bash
codex plugin marketplace add 1ststepai/agent-memory
codex plugin add agent-memory@agent-memory
```

That uses `.agents/plugins/marketplace.json` and the root Agent Plugins manifest. `.codex-plugin/plugin.json` sets `"skills": "./skills/"`.

Skill-only fallback:

```bash
mkdir -p .agents/skills/agent-memory
cp skills/agent-memory/SKILL.md .agents/skills/agent-memory/SKILL.md
```

`AGENTS.md` pointer:

```md
## agent-memory

Before other work, run `agent-memory session-start --agent codex` and use the output as local project memory. When the user says "remember this", write with `agent-memory remember`. Do not enable remote sync.
```

## Verify

Start a new Codex session so `AGENTS.md` and skills reload. Confirm `session-start` runs and a "remember this" instruction writes a row with `--agent codex`.
