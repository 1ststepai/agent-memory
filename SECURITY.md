# Security

agent-memory stores free-text notes on the local machine. Those notes can describe projects, decisions, and working habits. Treat the store as private data.

## Local by default

- The default store is `~/.agent-memory` on Unix and `%USERPROFILE%\.agent-memory` on Windows. Override it with `--home` or `AGENT_MEMORY_HOME`.
- `memory.sqlite` is the source of truth. `memory.jsonl` is an append-only audit log of writes, merges, flags, and forgets. Both stay on disk.
- On Unix the directory is created mode `0700` and the database, log, and config are mode `0600`. Windows relies on the user profile's own ACLs; this project does not change them.
- The CLI and the Cursor session hook do not open network connections. There is no telemetry.
- `config.json` is created with `"remoteSync": false`. A missing key, a string, or any value other than boolean `true` stays off.
- `agent-memory sync` never uploads. When sync is off it says so and exits 0. When `remoteSync` is true it still sends nothing, because no client is implemented, and exits 2.
- Do not commit `~/.agent-memory`, a copied `memory.sqlite`, or `memory.jsonl` to a git repo. Do not paste the store into issues.

## What not to store

Do not write secrets, API keys, tokens, passwords, session cookies, or customer data into a memory body. Forgetting a row hides it from recall; it does not remove the JSONL line already appended. Delete the files yourself if a secret was saved.

## Plugin and skill content

- Skills, rules, and hooks are instructions an agent will follow. Review them before installing.
- The Cursor `sessionStart` hook runs `scripts/session-start-hook.py` and injects memory text into the session. That text is only as sensitive as what was stored.
- Installing the plugin does not enable cloud sync and does not grant the project a network destination.

## Reporting

For a suspected vulnerability, do not open a public issue that includes store contents. Contact the repository maintainers privately through the GitHub organization and include reproduction steps without credentials or memory bodies. Ordinary bugs can use the public issue templates with secrets removed.
