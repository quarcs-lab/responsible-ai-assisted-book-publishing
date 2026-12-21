# Working from anywhere: three lanes, cloud first

This guide is for the owner of a project, away from the work Mac with only a phone or a tablet.
It explains the three ways to keep work moving, which one to choose, and what each needs once at the desk.
Work used to stall when a permission prompt waited at a terminal nobody was watching, and each lane below exists to remove one such wait.

## The three lanes

| Lane | Start it from the phone | It runs on | Use it for |
|---|---|---|---|
| 1. Issue and agent | Write an issue, then comment `@claude` | A GitHub machine, while every computer of yours is off | A bounded task with a clear "done when" |
| 2. Cloud session | The Code tab of the Claude app, or claude.ai/code | A fresh Ubuntu machine at Anthropic | Work that needs a conversation: exploring, revising, deciding as you go |
| 3. The work Mac | The same app, by Remote Control | The always-on work Mac | Only what the cloud cannot do, or what is much faster with files already on the Mac |

Start with lane 1 whenever the task can be written down in three lines, because it needs no session to stay open.
Use lane 2 when the task needs back-and-forth, and lane 3 when it needs the Mac itself.
Every lane ends the same way: a branch, a pull request, the checks, and a merge that only you make.

## Lane 1: an issue and a comment

On the phone, open the repository in the GitHub app, write an issue with the Task from a phone form, and add a comment that starts with `@claude`.
The agent replies with a plan and changes nothing until you reply `@claude go`.
It then pushes a `claude/` branch and posts a link, and you tap it and choose Create pull request.

Only the accounts in the repository variable `AGENT_TRIGGER_USERS` can start the agent, and only on an issue one of them opened.
A comment from anyone else is ignored, and so is the phrase in the middle of a sentence, so quoting it in a note starts nothing.
To act on someone else's issue, read it, then open your own issue that restates the task.

The agent cannot merge, cannot add labels, and cannot call `gh` at all, and the repository rules apply to it as they apply to you.
That makes lane 1 the safest lane as well as the cheapest, because nothing it does reaches `main` without your merge.
`.github/workflows/claude.yml` explains each limit in its opening comment.

The lane needs three things set once, at a computer: the secret `CLAUDE_CODE_OAUTH_TOKEN`, made with `claude setup-token`, the Claude GitHub App installed for the repository, and your login in `AGENT_TRIGGER_USERS`.
Running `/install-github-app` inside Claude Code does the first two together.
In this template all three were in place on 18 December 2026, with the app installed for every repository of the organization.

## Lane 2: a cloud session

Open the Code tab of the Claude app, choose the repository and its environment, and describe the task.
The session starts on a fresh machine, the session hook builds the pinned Python environment, and the work proceeds as it would on your computer.
When Claude has pushed a branch, the session shows a button that opens the pull request, which is the route to use if `gh` cannot reach GitHub from the session.

The environment is set up once, following `scripts/cloud/README.md`: the default Limited network, the setup script pasted in, and no variables.
A token never goes into the environment, because anyone who uses the environment can read it.
The cloud keeps a snapshot of the prepared machine for about two days, so later sessions start faster.

Large files that a project keeps in its data store are not in the clone.
The session hook names any that are missing, and `.venv/bin/python code/tools/datastore.py pull` fetches them with every digest checked.
Whether that pull works on a private repository is being tested on the branch `claude/datastore-cloud-test`, and `caching-and-data.md` says what to do if it does not.

## Lane 3: the work Mac by Remote Control

The work Mac runs `claude remote-control` for the project folder, started at login and restarted whenever it stops.
From the phone, open the Claude app and pick the session that carries the name of the project folder.
Every permission prompt then reaches the phone as a push notification, so nothing waits at the Mac.

The setup is described in `scripts/mac/README.md`, and it is done once, at the Mac.
Install the agent with `bash scripts/mac/install.sh`, keep the Mac on power with the lid open, and turn on push notifications in Claude Code with `/config`.
The notification setting is called Push when actions required, and without it a prompt waits silently.

Keep lane 3 for what genuinely needs the Mac.
It holds whatever the Mac holds, including files and caches that are not in the repository, and that is both its use and its risk.
A task that the cloud can do should run in the cloud, where a mistake touches nothing but a throwaway machine.

## Hearing back without opening GitHub

GitHub sends an email when an agent comments, when a check fails, and when a pull request waits for review.
Those emails reach the inbox on the phone, and Claude Duet, which reads that inbox, can summarize them in its brief.
Duet can also draft an issue in the short form for you to paste into GitHub, but no official page confirms that it can open an issue or start a session by itself.

A daily digest is available as well, and it is switched off until you ask for it.
Set the repository variable `STATUS_ISSUE` to the number of an issue, for example a pinned Status board, and subscribe to that issue.
Every day a workflow then posts one comment listing the open pull requests, their risk class, and their failing checks, and GitHub emails it to you.

## What still needs the desk

A high-risk pull request is merged only after you read its diff and its compiled PDF on a large screen, and then add the label `desk-reviewed`.
Settings on GitHub, tokens, app installations and the setup of each lane are done at a computer and only by you.
Everything else in the loop can move from the phone, which is the point of the three lanes.

## Where the facts on this page come from

The lane descriptions follow `.github/workflows/claude.yml`, `scripts/cloud/README.md` and `scripts/mac/README.md` as they stood on 18 December 2026.
The setting name Push when actions required comes from the Claude Code documentation on Remote Control, read the same day.
The variables and the secret of this repository were listed with `gh variable list` and `gh secret list` on the work Mac on 18 December 2026, and the installed apps with `gh api orgs/quarcs-lab/installations`.
`.venv/bin/python code/tools/datastore.py pull` was run the same day, on the branch `claude/datastore-cloud-test`, and it fetched the test file with every digest checked.
`claude setup-token`, `/install-github-app` and `bash scripts/mac/install.sh` were not run for this page, because each changes a live setup, so they follow the files named above.
