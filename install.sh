#!/usr/bin/env bash
# Install side-compact: link the summariser script and the skill into ~/.claude,
# and point you at the optional shell function.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

mkdir -p ~/.claude/scripts ~/.claude/skills

ln -sf "$REPO/summarise_session.py" ~/.claude/scripts/summarise_session.py
echo "Linked ~/.claude/scripts/summarise_session.py"

ln -sf "$REPO/skills/side-compact" ~/.claude/skills/side-compact
echo "Linked ~/.claude/skills/side-compact"

echo
echo "Installed. The /side-compact skill is now available in Claude Code."
echo "For the terminal command, add this to your ~/.zshrc:"
echo
echo "    source \"$REPO/shell/side-compact.zsh\""
