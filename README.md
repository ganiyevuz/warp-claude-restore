# warp-claude-restore

Close [Warp](https://www.warp.dev), open it again, and every tab that had
[Claude Code](https://claude.com/claude-code) running resumes the same conversation.

Warp already restores your tabs, but not the programs inside them. This setup fills that gap.

## Install

Needs macOS, zsh, Warp and Claude Code.

```sh
gh repo clone ganiyevuz/warp-claude-restore
cd warp-claude-restore
./install.sh
```

Also check that Warp's own restore is on (it is by default):
**Settings > Features > Restore windows, tabs, and panes on startup**.

Claude sessions that were already open when you installed are not saved yet. Exit them
and run `claude --continue` once.

## Use

Quit Warp with **Cmd+Q**, without closing the tabs first. Open it again and the sessions
come back on their own.

| What you do | What happens |
| --- | --- |
| Quit Warp with Claude open | The conversation resumes in the same tab |
| Leave Claude with `/exit`, Ctrl+C twice or Ctrl+D | It stays closed |
| Close Warp before sending a first message | A new, empty Claude opens |

Launch options are kept too, including the model, permission mode, and anything that limits
Claude, such as `--disallowedTools`, `--tools` or `--settings`. If a session used an option
this setup doesn't know, it comes back without `--dangerously-skip-permissions` and other
options that loosen permissions, and Claude asks as usual.

## Limits

- Closing Warp still stops whatever Claude is doing. The conversation comes back, but you
  have to tell it to continue.
- In your home folder, Claude may ask you to trust the folder each time.
- Only Warp is covered: not tmux inside Warp, and not the terminals in other apps.

## How it works

1. Warp gives each pane an ID (`WARP_TERMINAL_SESSION_UUID`) and reuses it when it restores
   that pane.
2. A Claude Code `SessionStart` hook saves the conversation ID and launch options to
   `~/.claude/warp-restore/<pane ID>.json`.
3. A `SessionEnd` hook deletes that file if you chose to leave. If the terminal was closed
   instead, the file stays.
4. When a restored pane starts its shell, `~/.zshrc` finds the file and runs
   `claude --resume <conversation ID>` as if you had typed it.

| File | Purpose |
| --- | --- |
| `warp-claude.py` | The hooks, and the command to resume |
| `warp-claude.zsh` | Runs that command in a restored pane |
| `configure.py` | Edits `~/.claude/settings.json` and `~/.zshrc`, with backups |

## If a tab doesn't come back

Run `claude --resume` in it and pick the conversation. If it keeps happening after a Warp
update, check that `echo $WARP_TERMINAL_SESSION_UUID` still prints an ID.

## Uninstall

```sh
./uninstall.sh
```
