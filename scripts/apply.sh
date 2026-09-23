#!/usr/bin/env bash
# Install agent-memory skills and the local CLI. Does not enable remote sync.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILL_SRC="$ROOT/skills/agent-memory/SKILL.md"
RULE_SRC="$ROOT/rules/agent-memory.mdc"
PKG_SRC="$ROOT/agent_memory"

usage() {
  cat <<'USAGE'
Usage: ./scripts/apply.sh

Copies the skill into user skill dirs (Cursor, Claude, Codex, Gemini),
copies the Cursor always-apply rule, and installs the CLI under
~/.agent-memory. Creates config.json with remoteSync false if missing.
Does not upload anything and does not edit CLAUDE.md or GEMINI.md.
USAGE
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi
if [[ $# -gt 0 ]]; then
  echo "error: unknown option: $1" >&2
  usage >&2
  exit 1
fi

if [[ ! -f "$SKILL_SRC" ]]; then
  echo "error: missing skill at $SKILL_SRC" >&2
  exit 1
fi

HOME_DIR="${HOME:-}"
if [[ -z "$HOME_DIR" ]]; then
  echo "error: HOME is not set" >&2
  exit 1
fi

install_skill() {
  local dest_dir="$1"
  mkdir -p "$dest_dir"
  cp "$SKILL_SRC" "$dest_dir/SKILL.md"
  echo "  installed skill → $dest_dir/SKILL.md"
}

echo "Applying agent-memory..."

install_skill "$HOME_DIR/.cursor/skills/agent-memory"
install_skill "$HOME_DIR/.claude/skills/agent-memory"
install_skill "$HOME_DIR/.codex/skills/agent-memory"
install_skill "$HOME_DIR/.agents/skills/agent-memory"
install_skill "$HOME_DIR/.gemini/skills/agent-memory"

mkdir -p "$HOME_DIR/.cursor/rules"
cp "$RULE_SRC" "$HOME_DIR/.cursor/rules/agent-memory.mdc"
echo "  installed rule → $HOME_DIR/.cursor/rules/agent-memory.mdc"

DEST="$HOME_DIR/.agent-memory"
mkdir -p "$DEST/agent_memory"
cp "$PKG_SRC"/*.py "$DEST/agent_memory/"
cat > "$DEST/agent-memory" << 'EOF'
#!/usr/bin/env bash
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m agent_memory "$@"
EOF
chmod +x "$DEST/agent-memory"
if [[ "$(uname -s)" != "MINGW"* && "$(uname -s)" != "Windows_NT" ]]; then
  chmod 700 "$DEST" || true
fi
echo "  installed CLI → $DEST/agent-memory"

PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" AGENT_MEMORY_HOME="$DEST" python3 -m agent_memory init >/dev/null

echo
echo "Success: agent-memory applied."
echo "  Store: $DEST (remote sync off)"
echo "  CLI: $DEST/agent-memory"
echo "  Skills: ~/.cursor, ~/.claude, ~/.codex, ~/.agents, ~/.gemini"
echo
echo "Try: $DEST/agent-memory remember --type fact --agent user \"agent-memory is installed\""
echo "Remote sync stays off. Nothing was uploaded."
