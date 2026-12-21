#!/bin/bash
# Keeps one Remote Control server alive for one project folder (lane 3, issue #9).
#
# launchd runs a COPY of this file that scripts/mac/install.sh placed outside
# the repository, so an edit to this file changes nothing until the owner runs
# the installer again. Arguments: the project folder and the session name.
#
# It makes sure a tmux session of that name exists and runs
# `claude remote-control` in the project folder, restarting it if it exits,
# and then waits for as long as the tmux session lives. If the session ends,
# this script ends, and launchd starts it again.

set -u
PROJECT_DIR=${1:?usage: rc-keepalive.sh <project folder> <session name>}
SESSION=${2:?usage: rc-keepalive.sh <project folder> <session name>}

cd "$PROJECT_DIR" || { echo "[rc] cannot enter $PROJECT_DIR"; exit 1; }
command -v tmux >/dev/null 2>&1 || { echo "[rc] tmux not found on PATH"; exit 1; }
command -v claude >/dev/null 2>&1 || { echo "[rc] claude not found on PATH"; exit 1; }

if ! tmux has-session -t "=$SESSION" 2>/dev/null; then
  echo "[rc] $(date '+%F %T') starting tmux session $SESSION in $PROJECT_DIR"
  # --spawn worktree: each session started from the phone gets its own git
  # worktree, so two tasks never edit the same files at once.
  tmux new-session -d -s "$SESSION" -c "$PROJECT_DIR" \
    "while true; do claude remote-control --spawn worktree --name '$SESSION'; echo '[rc] remote-control exited; restarting in 15 s'; sleep 15; done"
fi

while tmux has-session -t "=$SESSION" 2>/dev/null; do
  sleep 60
done
echo "[rc] $(date '+%F %T') tmux session $SESSION ended"
exit 0
