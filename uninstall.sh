#!/bin/sh
# Remove everything install.sh added. Claude conversations are not touched.
set -eu
cd "$(dirname "$0")"

/usr/bin/python3 configure.py remove
rm -f "$HOME/.claude/scripts/warp-claude.py" "$HOME/.claude/scripts/warp-claude.zsh"
rm -f "$HOME"/.claude/warp-restore/*.json
rmdir "$HOME/.claude/warp-restore" 2>/dev/null || true

echo "Removed."
