# side-compact: summarise the current Claude Code session with a cheaper model,
# then relaunch a fresh session seeded from that summary.
# Source this file from your ~/.zshrc:  source /path/to/side-compact/shell/side-compact.zsh
#
# Usage: side-compact [-m <model>] [-d brief|detailed] [-e <effort>] [-n]
#   -m  model to summarise with (default: sonnet)
#   -d  summary depth (default: detailed)
#   -e  reasoning effort: low|medium|high|xhigh|max (default: low)
#   -n  write the summary only; don't relaunch claude
side-compact() {
  emulate -L zsh
  local model="sonnet" detail="detailed" effort="low" resume=1
  while [[ $1 == -* ]]; do
    case $1 in
      -m|--model)  model=$2; shift 2 ;;
      -d|--detail) detail=$2; shift 2 ;;
      -e|--effort) effort=$2; shift 2 ;;
      -n|--no-resume) resume=0; shift ;;
      *) echo "usage: side-compact [-m <model>] [-d brief|detailed] [-e <effort>] [-n]" >&2; return 1 ;;
    esac
  done
  local out_dir="$HOME/.claude/session-summaries"
  mkdir -p "$out_dir"
  local summary
  summary=$(python3 "$HOME/.claude/scripts/summarise_session.py" \
    --model "$model" --detail "$detail" --effort "$effort" \
    --cwd "$PWD" --out-dir "$out_dir") || return 1
  echo "Session summary: $summary"
  (( resume )) || return 0
  claude "Read the session summary at $summary and continue from where it leaves off."
}
