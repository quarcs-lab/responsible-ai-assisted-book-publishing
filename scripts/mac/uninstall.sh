#!/bin/bash
# Remove the Remote Control keep-alive that scripts/mac/install.sh set up.
#
#   bash scripts/mac/uninstall.sh [--dry-run] [project folder]
#
# --dry-run prints every command it would run and changes nothing. It stops
# the launchd agent, ends the tmux session, and deletes the agent file and the
# copied keep-alive script. The log file is kept.

set -euo pipefail

DRY=0
PROJECT_DIR=""
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY=1 ;;
    -h | --help) sed -n '2,9p' "$0"; exit 0 ;;
    -*) echo "Unknown option: $arg" >&2; exit 2 ;;
    *) PROJECT_DIR=$arg ;;
  esac
done

HERE=$(cd "$(dirname "$0")" && pwd)
PROJECT_DIR=$(cd "${PROJECT_DIR:-$HERE/../..}" && pwd)
NAME=$(printf '%s' "$(basename "$PROJECT_DIR")" | tr -c 'A-Za-z0-9._-' '-')
LABEL="com.claude.remote-control.$NAME"
KEEPALIVE="$HOME/Library/Application Support/claude-remote-control/rc-keepalive-$NAME.sh"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
DOMAIN="gui/$(id -u)"

run() {
  printf '+'; printf ' %q' "$@"; printf '\n'
  if [ "$DRY" = 0 ]; then "$@"; fi
}

[ "$(uname -s)" = Darwin ] || { echo "This script is for macOS (launchd)." >&2; exit 1; }
[ "$DRY" = 1 ] && echo "--- commands (dry run: none is executed) ---"

if [ "$DRY" = 1 ] || launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; then
  run launchctl bootout "$DOMAIN/$LABEL"
fi
if [ "$DRY" = 1 ] || { command -v tmux >/dev/null 2>&1 && tmux has-session -t "=$NAME" 2>/dev/null; }; then
  run tmux kill-session -t "=$NAME"
fi
run rm -f "$PLIST" "$KEEPALIVE"
if [ "$DRY" = 1 ]; then
  echo "Dry run: nothing was removed."
else
  echo "Removed the keep-alive for $NAME. The log in ~/Library/Logs was kept."
fi
