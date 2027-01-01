#!/bin/sh
# Install: copies the two scripts, adds two Claude Code hooks and one ~/.zshrc line.
set -eu
cd "$(dirname "$0")"

[ "$(uname)" = Darwin ] || { echo "This setup is for macOS only." >&2; exit 1; }
/usr/bin/python3 -c '' 2>/dev/null || { echo "Python is missing. Run: xcode-select --install" >&2; exit 1; }

mkdir -p "$HOME/.claude/scripts"
install -m 755 warp-claude.py "$HOME/.claude/scripts/warp-claude.py"
install -m 644 warp-claude.zsh "$HOME/.claude/scripts/warp-claude.zsh"
/usr/bin/python3 configure.py add

echo "Done. Claude sessions you start in Warp from now on will come back after a restart."
