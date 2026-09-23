# Contributing

## Before you start

1. Read [README.md](README.md), [INSTALL.md](INSTALL.md), [SECURITY.md](SECURITY.md), and [SKILL.md](SKILL.md).
2. Keep the default local. Do not add a network call, telemetry, or a sync client that runs unless `remoteSync` is boolean true — and do not implement a silent upload behind that flag without a separate, explicit design.
3. Keep the skill body in one place: [`skills/agent-memory/SKILL.md`](skills/agent-memory/SKILL.md). The root `SKILL.md` must match it byte for byte.
4. Python 3.9+ standard library only. Do not add a dependency for something `sqlite3`, `argparse`, or `difflib` already does.

## Checks

```bash
python3 -m unittest discover -s tests -v
python3 scripts/validate-plugins.py
python3 -m compileall -q agent_memory scripts
```

Cover write/read, query filters, dedup merge vs flag, and plugin packaging when you change those paths.

## Pull requests

Keep the change focused. Say which host behavior changed (Cursor hook, Claude skill, Codex marketplace, Gemini skill path) and which commands you ran.
