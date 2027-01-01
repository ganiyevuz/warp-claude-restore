#!/usr/bin/env python3
"""Add or remove the hooks in ~/.claude/settings.json and the line in ~/.zshrc.

Used by install.sh and uninstall.sh. Safe to run again: it only writes a file
that needs changing, and backs that file up first.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

SETTINGS = Path.home() / ".claude" / "settings.json"
ZSHRC = Path(os.environ.get("ZDOTDIR") or Path.home()) / ".zshrc"
HOOKS = {
    "SessionStart": "/usr/bin/python3 $HOME/.claude/scripts/warp-claude.py start",
    "SessionEnd": "/usr/bin/python3 $HOME/.claude/scripts/warp-claude.py end",
}
COMMENT = "# Warp: reopen the Claude session each tab had when Warp was closed"
SOURCE = "source ~/.claude/scripts/warp-claude.zsh"


def save(path, old, new):
    if new == old:
        print(f"already up to date: {path}")
        return
    path = path.resolve()  # keep dotfile symlinks intact
    if path.exists():
        backup = path.with_name(f"{path.name}.bak-{time.strftime('%Y%m%d-%H%M%S')}")
        shutil.copy2(path, backup)
        print(f"backup: {backup}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(new)
    if path.exists():
        shutil.copymode(path, tmp)
    tmp.replace(path)
    print(f"updated: {path}")


def without(groups, command):
    """Drop our hook from an event, leaving every other hook as it was."""
    kept = []
    for group in groups:
        hooks = [h for h in group.get("hooks", []) if h.get("command") != command]
        if len(hooks) == len(group.get("hooks", [])):
            kept.append(group)
        elif hooks:
            kept.append({**group, "hooks": hooks})
    return kept


def settings(add):
    old = SETTINGS.read_text() if SETTINGS.exists() else ""
    data = json.loads(old or "{}")
    changed = False
    for event, command in HOOKS.items():
        groups = data.get("hooks", {}).get(event, [])
        present = any(h.get("command") == command for g in groups for h in g.get("hooks", []))
        if add == present:
            continue
        changed = True
        if add:
            data.setdefault("hooks", {})[event] = groups + [
                {"hooks": [{"type": "command", "command": command, "timeout": 10}]}]
        elif kept := without(groups, command):
            data["hooks"][event] = kept
        else:
            del data["hooks"][event]
    save(SETTINGS, old, json.dumps(data, indent=2, ensure_ascii=False) + "\n" if changed else old)


def zshrc(add):
    old = ZSHRC.read_text() if ZSHRC.exists() else ""
    lines = old.splitlines()
    new = old
    if add and SOURCE not in lines:
        new = f"{old.rstrip()}\n\n{COMMENT}\n{SOURCE}\n".lstrip("\n")
    elif not add and SOURCE in lines:
        new = "\n".join(l for l in lines if l not in (SOURCE, COMMENT)).rstrip() + "\n"
    save(ZSHRC, old, new)


if __name__ == "__main__":
    adding = {"add": True, "remove": False}[sys.argv[1]]
    settings(adding)
    zshrc(adding)
