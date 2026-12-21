# `scripts/mac/`: keep a Remote Control session alive on the work Mac

Lane 3 of the remote workflow (issue #9) is the backup for what the cloud cannot do, and it runs Claude on the always-on work Mac.
You reach it from the Claude app or from claude.ai/code, and every permission prompt arrives on the phone as a push notification.
This folder holds a launchd agent that starts `claude remote-control` at login and restarts it whenever it stops.

## Why Remote Control, and not a background session

A background session started with `claude --bg` returns at once and keeps working, but it is reached with `claude attach` on the Mac itself.
When such a session needs a permission, it waits for someone at that terminal, which is how phone work used to stall.
Remote Control shows the session on the phone instead, so the same prompt is answered from anywhere.

## Install it, once, at the Mac

1. Install tmux if it is missing, with `brew install tmux`.
2. Open the project folder in a terminal and run `claude` once, so the folder is trusted, then quit.
3. Run `bash scripts/mac/install.sh --dry-run` and read the commands it prints.
4. Run `bash scripts/mac/install.sh` to install the agent for this project folder.
5. In Claude Code, run `/config` and turn on push notifications for when actions are required.

The first start may ask on the Mac for access to the folder that holds the project, such as Documents, and you allow it once.
Keep the Mac on power, because the agent blocks idle sleep at all times but blocks full system sleep only on power.
A closed lid still sends most Macs to sleep unless an external display is attached, so leave the lid open.

## What it installs, and why a copy

The installer copies `rc-keepalive.sh` to `~/Library/Application Support/claude-remote-control/` and points launchd at that copy.
An agent that later edits the script inside the repository therefore changes nothing that runs at login, until you install again.
The agent file goes to `~/Library/LaunchAgents/`, the log goes to `~/Library/Logs/`, and the installer writes nothing inside the repository.

## Day to day

From the phone, open the Claude app or claude.ai/code and pick the session that carries the name of the project folder.
Each session you start from there gets its own git worktree, so two tasks never edit the same files at once.
At the desk, `tmux attach -t <folder name>` shows the server, and `Ctrl-b d` leaves it running.

## Remove it

Run `bash scripts/mac/uninstall.sh --dry-run` to see the commands, then run it without the flag.
It stops the agent, ends the tmux session, and deletes the agent file and the copied script, and it keeps the log.
Nothing else on the Mac changes, because the installer touched nothing else.
