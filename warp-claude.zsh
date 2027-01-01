# Resume the Claude session this Warp pane had when Warp was last closed.
# Sourced from ~/.zshrc; the records are written by warp-claude.py (Claude hooks).
if [[ -o interactive && $TERM_PROGRAM == WarpTerminal && -z $TMUX \
      && -f ~/.claude/warp-restore/$WARP_TERMINAL_SESSION_UUID.json ]]; then
  typeset -g _warp_claude_cmd="$(/usr/bin/python3 ~/.claude/scripts/warp-claude.py command $PPID)"
  if [[ -n $_warp_claude_cmd ]]; then
    # Submit it as a typed command, once Warp has finished setting the shell up,
    # so Warp shows it as a normal running block.
    _warp_claude_line_init() {
      [[ -n $WARP_BOOTSTRAPPED && -n $_warp_claude_cmd ]] || return 0
      BUFFER=$_warp_claude_cmd
      unset _warp_claude_cmd
      add-zle-hook-widget -d line-init _warp_claude_line_init
      zle accept-line
    }
    autoload -Uz add-zle-hook-widget
    add-zle-hook-widget line-init _warp_claude_line_init
  fi
fi
