#!/bin/bash
# Install the Remote Control keep-alive for one project folder (lane 3, issue #9).
#
#   bash scripts/mac/install.sh [--dry-run] [project folder]
#
# Run it yourself, at the Mac: nothing installs itself. --dry-run prints every
# command it would run and changes nothing (it only writes the agent file to a
# temporary path, to check it with plutil, and deletes it again).
# The project folder defaults to the repository that holds this script.
#
# What it installs, all under your home folder:
#   ~/Library/Application Support/claude-remote-control/rc-keepalive-<name>.sh
#       a COPY of scripts/mac/rc-keepalive.sh, so a later edit inside the
#       repository runs nowhere until you install again;
#   ~/Library/LaunchAgents/com.claude.remote-control.<name>.plist
#       a launchd agent that starts that copy at login, restarts it if it ends,
#       and keeps the Mac awake while it runs (caffeinate -i -s: no idle
#       sleep, and no system sleep on power);
#   ~/Library/Logs/claude-remote-control-<name>.log
# Undo with scripts/mac/uninstall.sh.

set -euo pipefail

DRY=0
PROJECT_DIR=""
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY=1 ;;
    -h | --help) sed -n '2,21p' "$0"; exit 0 ;;
    -*) echo "Unknown option: $arg" >&2; exit 2 ;;
    *) PROJECT_DIR=$arg ;;
  esac
done

HERE=$(cd "$(dirname "$0")" && pwd)
PROJECT_DIR=$(cd "${PROJECT_DIR:-$HERE/../..}" && pwd)
NAME=$(printf '%s' "$(basename "$PROJECT_DIR")" | tr -c 'A-Za-z0-9._-' '-')
LABEL="com.claude.remote-control.$NAME"
SUPPORT="$HOME/Library/Application Support/claude-remote-control"
KEEPALIVE="$SUPPORT/rc-keepalive-$NAME.sh"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOGFILE="$HOME/Library/Logs/claude-remote-control-$NAME.log"
DOMAIN="gui/$(id -u)"

run() {
  printf '+'; printf ' %q' "$@"; printf '\n'
  if [ "$DRY" = 0 ]; then "$@"; fi
}

xml() { sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g' -e 's/>/\&gt;/g' <<<"$1"; }

[ "$(uname -s)" = Darwin ] || { echo "This installer is for macOS (launchd)." >&2; exit 1; }
[ -f "$HERE/rc-keepalive.sh" ] || { echo "Missing $HERE/rc-keepalive.sh" >&2; exit 1; }
git -C "$PROJECT_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1 \
  || { echo "$PROJECT_DIR is not a git repository; worktree mode needs one." >&2; exit 1; }

missing=0
for tool in claude tmux; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "Missing: $tool. Install it first (tmux: brew install tmux)." >&2
    missing=1
  fi
done
if [ "$missing" = 1 ] && [ "$DRY" = 0 ]; then exit 1; fi

# launchd starts agents with a bare PATH, so name the folders of every tool
# the sessions use: claude, tmux, git, gh, uv (the SessionStart hook), python3.
path_dirs=""
for tool in claude tmux git gh uv python3; do
  if found=$(command -v "$tool" 2>/dev/null); then
    dir=$(dirname "$found")
    case ":$path_dirs:" in *":$dir:"*) ;; *) path_dirs="${path_dirs:+$path_dirs:}$dir" ;; esac
  fi
done
AGENT_PATH="${path_dirs:+$path_dirs:}/usr/bin:/bin:/usr/sbin:/sbin"

TMP_PLIST=$(mktemp -t claude-rc-plist)
trap 'rm -f "$TMP_PLIST"' EXIT
cat >"$TMP_PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>$(xml "$LABEL")</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/caffeinate</string>
    <string>-i</string>
    <string>-s</string>
    <string>/bin/bash</string>
    <string>$(xml "$KEEPALIVE")</string>
    <string>$(xml "$PROJECT_DIR")</string>
    <string>$(xml "$NAME")</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key>
    <string>$(xml "$AGENT_PATH")</string>
    <key>LANG</key>
    <string>en_US.UTF-8</string>
  </dict>
  <key>WorkingDirectory</key>
  <string>$(xml "$PROJECT_DIR")</string>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>ThrottleInterval</key>
  <integer>60</integer>
  <key>StandardOutPath</key>
  <string>$(xml "$LOGFILE")</string>
  <key>StandardErrorPath</key>
  <string>$(xml "$LOGFILE")</string>
</dict>
</plist>
EOF
plutil -lint "$TMP_PLIST"

echo "Project:  $PROJECT_DIR"
echo "Session:  $NAME (tmux and claude.ai/code)"
echo "Agent:    $PLIST"
[ "$DRY" = 1 ] && { echo "--- agent file ---"; cat "$TMP_PLIST"; echo "--- commands (dry run: none is executed) ---"; }

run mkdir -p "$SUPPORT" "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
run install -m 0755 "$HERE/rc-keepalive.sh" "$KEEPALIVE"
run install -m 0644 "$TMP_PLIST" "$PLIST"
if launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; then
  run launchctl bootout "$DOMAIN/$LABEL"
fi
run launchctl bootstrap "$DOMAIN" "$PLIST"

cat <<EOF

Next steps:
  - At the desk, look at the server:   tmux attach -t $NAME   (detach: Ctrl-b d)
  - From the phone: open the Claude app or claude.ai/code; the session is named $NAME.
  - In Claude Code, run /config and turn on push notifications for when actions are
    required, so a permission prompt reaches the phone.
  - The first start may ask, on this Mac, for access to the folder that holds the
    project (for example Documents). Allow it once.
  - Log: $LOGFILE
EOF
