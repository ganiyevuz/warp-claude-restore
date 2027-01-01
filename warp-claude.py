#!/usr/bin/env python3
"""Bring Claude Code sessions back after Warp is closed and reopened.

Warp gives every pane a UUID ($WARP_TERMINAL_SESSION_UUID) and reuses it when it
restores that pane. While Claude runs in a pane we keep one small record under
that UUID; the restored pane finds the record and resumes the same conversation.

  start / end   Claude Code SessionStart / SessionEnd hooks (JSON on stdin)
  command       printed by a new Warp shell: what to run to resume, or nothing
"""
import ctypes
import json
import os
import re
import shlex
import struct
import subprocess
import sys
from pathlib import Path

STATE = Path.home() / ".claude" / "warp-restore"
# Exits the person chose. Anything else (Warp closing, a crash) keeps the record.
CHOSEN_EXITS = {"prompt_input_exit", "logout"}
# Launch options to repeat on resume, by how many values they take. Options that
# restrict a session matter most: losing one would bring it back with more access.
SWITCHES = {
    "--dangerously-skip-permissions", "--allow-dangerously-skip-permissions",
    "--restricted", "--safe-mode", "--bare", "--strict-mcp-config",
    "--disable-slash-commands", "--chrome", "--no-chrome",
}
VALUED = {
    "--model", "--effort", "--permission-mode", "--permission-prompts", "--settings",
    "--setting-sources", "--agent", "--agents", "--system-prompt",
    "--append-system-prompt", "--plugin-dir", "--plugin-url",
}
VARIADIC = {
    "--allowedTools", "--allowed-tools", "--disallowedTools", "--disallowed-tools",
    "--tools", "--mcp-config", "--add-dir",
}
# Known options that are left out on purpose: they don't limit what Claude may do.
DROPPED = {
    "-c", "--continue", "-r", "--resume", "--fork-session", "--session-id", "--from-pr",
    "--teleport", "-n", "--name", "-w", "--worktree", "--tmux", "--verbose", "-d",
    "--debug", "--debug-file", "--ide", "--brief", "--ax-screen-reader", "--betas",
    "--prompt-suggestions", "--remote-control", "--allow-account-switch",
    "--fallback-model", "--autocompact",
}
# Given up when an option is not recognised, since it may have been a restriction.
LOOSENING = {
    "--dangerously-skip-permissions", "--allow-dangerously-skip-permissions",
    "--allowedTools", "--allowed-tools",
}
LOOSE_MODES = {"bypassPermissions", "acceptEdits", "auto"}


def ps(pid, field):
    out = subprocess.run(["/bin/ps", "-o", f"{field}=", "-p", str(pid)],
                         capture_output=True, text=True)
    return out.stdout.strip()


def argv(pid):
    """The exact argument list, so flag-like text inside a prompt is never a flag."""
    libc = ctypes.CDLL(None)
    mib = (ctypes.c_int * 3)(1, 49, pid)  # CTL_KERN, KERN_PROCARGS2
    size = ctypes.c_size_t(1 << 20)
    buf = ctypes.create_string_buffer(size.value)
    if libc.sysctl(mib, 3, buf, ctypes.byref(size), None, ctypes.c_size_t(0)) != 0:
        return []
    raw = buf.raw[:size.value]
    count = struct.unpack("i", raw[:4])[0]
    rest = raw[raw.index(b"\0", 4):].lstrip(b"\0")
    return [a.decode(errors="replace") for a in rest.split(b"\0")[:count]]


def kept_flags(args):
    groups, unknown, i = [], False, 0  # groups: [option, value, ...] as typed
    while i < len(args) and args[i] != "--":
        arg = args[i]
        name, eq, value = arg.partition("=")
        i += 1
        if name in SWITCHES | VALUED | VARIADIC:
            group = [name, value] if eq else [name]
            if not eq and name in VALUED:
                group += args[i:i + 1]
                i += 1
            elif not eq and name in VARIADIC:
                while i < len(args) and not args[i].startswith("-"):
                    group.append(args[i])
                    i += 1
            groups.append(group)
        elif arg.startswith("-") and name not in DROPPED:
            unknown = True
    if unknown:
        groups = [g for g in groups if g[0] not in LOOSENING
                  and not (g[0] == "--permission-mode" and g[-1] in LOOSE_MODES)]
    return [part for group in groups for part in group]


def claude_pid():
    """The interactive Claude this hook belongs to, or None for nested/headless ones."""
    pid = os.getppid()
    while pid > 1:
        args = argv(pid)
        if args and os.path.basename(args[0]) == "claude":
            headless = {"-p", "--print"} & set(args)
            return None if headless or ps(pid, "tty") in ("", "??") else pid
        pid = int(ps(pid, "ppid") or 0)
    return None


def record_path():
    uuid = os.environ.get("WARP_TERMINAL_SESSION_UUID", "")
    if (os.environ.get("TERM_PROGRAM") != "WarpTerminal" or os.environ.get("TMUX")
            or not re.fullmatch(r"[0-9a-f]{32}", uuid)):
        return None
    return STATE / f"{uuid}.json"


def start(path, event, pid):
    shell = int(ps(pid, "ppid"))
    record = {
        "session_id": event["session_id"],
        "transcript": event.get("transcript_path", ""),
        "cwd": os.environ.get("CLAUDE_PROJECT_DIR") or event["cwd"],
        "flags": kept_flags(argv(pid)[1:]),
        "warp_pid": int(ps(shell, "ppid")),
    }
    STATE.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.touch(mode=0o600)  # options can hold inline settings
    tmp.write_text(json.dumps(record, indent=1))
    tmp.replace(path)


def end(path, event):
    if event.get("reason") not in CHOSEN_EXITS or not path.exists():
        return
    if json.loads(path.read_text())["session_id"] == event.get("session_id"):
        path.unlink()


def command(path, warp_pid):
    record = json.loads(path.read_text())
    if record["warp_pid"] == warp_pid:
        return  # same Warp run: this pane was never closed and restored
    parts = ["claude"]
    # A session with no messages yet has nothing on disk to resume.
    if os.path.exists(record["transcript"]):
        parts += ["--resume", record["session_id"]]
    line = shlex.join(parts + record["flags"])
    if os.path.realpath(record["cwd"]) != os.path.realpath(os.getcwd()):
        line = f"cd {shlex.quote(record['cwd'])} && {line}"
    print(line)


def main():
    path = record_path()
    if path is None:
        return
    mode = sys.argv[1]
    if mode == "command":
        if path.exists():
            command(path, int(sys.argv[2]))
        return
    event = json.load(sys.stdin)
    pid = claude_pid()
    if pid is not None:
        start(path, event, pid) if mode == "start" else end(path, event)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # never let this break Claude or the shell
        print(f"warp-claude: {exc}", file=sys.stderr)
