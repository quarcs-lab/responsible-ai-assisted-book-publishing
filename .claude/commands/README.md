# The slash commands, and the one that is missing

This directory holds the repeatable procedures of this repository as slash commands.
A command exists when a task is done often enough that the order of its steps should not be reinvented, and when getting that order wrong costs a human real review time.
Each one is a markdown file with YAML frontmatter, and the body is the instruction the agent follows.

## The set

| Command | What it does | Why it is a command |
|---|---|---|
| `/write-carlos-style` | Drafts or revises a section in the house style, then runs `scripts/checks/style.py` and reports what fired. | The rules live in `docs/style_guide_carlos.md`, and prose written before reading them is prose that gets rewritten. |
| `/paragraph-audit` | Finds every paragraph under three sentences and proposes a concrete third sentence built only from numbers already on the page. | The three-sentence rule is the most frequently broken one, and the fix is where invented numbers get in. |
| `/decide` | Appends a `DECISIONS.md` entry with all eight fields filled, and the matching dated line in `LOG.md`. | A decision log is only worth reading if every entry has the same shape and names what was rejected. |
| `/verify` | Runs the merge gate and the out-of-band tiers, then reports what passed, what failed, and what a human still has to check by eye. | The tiers are easy to run and easy to misread, and the last column is the one that matters. |
| `/submission` | Proves `submission/` has not drifted, then reports the gate table and every remaining `[FILL` marker with its file and line. | Two placeholder scans in this repository disagree on purpose, and reading the wrong exit code as permission is expensive. |

Three of them refuse rather than guess.
`/decide` refuses to write an entry whose rejected alternatives are empty, because a choice with no alternative is not a decision.
`/paragraph-audit` refuses to propose a sentence carrying a number the page does not already hold, and `/submission` refuses to report anything before the anti-drift check has run.

## There is deliberately no `/commit` command

This repository will not ship a command that drafts a commit message, and the omission is the most considered thing in this directory.

The commit format in `CLAUDE.md` requires a body that states the verification actually run.
That sentence is the load-bearing part of the whole workflow, because it is the claim a human reads when deciding whether to trust a diff.
It is worth something only when it reports a command that was executed and an output that was observed.

A command that drafts that sentence would make it cheap to compose and easy to believe.
An agent asked to write a plausible verification line will write a plausible verification line, and a plausible line is indistinguishable from a true one at the moment a reviewer reads it.
The correct order is to run the verification, read what it printed, and then write down what happened, which is a sequence no template can shorten.

So the verification sentence is earned by running `/verify` and reading the output.
Writing the commit message afterwards is a thirty-second job, and the thirty seconds are the point.
A computer can never be held accountable, so the sentence a human signs must be one that a human can check.

## The permission file

`.claude/settings.json` is the machine-enforced half of `CLAUDE.md`, and it is curated rather than accumulated.
It replaced a stale local allowlist of thirty-six entries, several of which named an absolute path that no longer exists on any machine.
Every path in it is relative, so the file works in a clone, in a worktree, and in a container.

The allow list covers the commands this workflow actually runs: the pipeline, the tests, the prose checks, the audit and robustness and replication scripts, `latexmk`, read-only `git` and `gh`, and the write steps of the issue-driven loop.
The two scripts that can rewrite a shipped file are allowed only in their reading modes, so `build_submission.py --check` and `inline_estimates.py --check` run freely while the writing forms prompt.

The write steps are allowed so that the workflow runs from any device, including a Remote Control session on a phone, where a prompt for every commit turns into a reason to walk back to the desk.
Branching, `git add`, `git commit`, `gh issue create`, and `gh pr create` run without a prompt, and `git push` runs without one only toward an `issue-*` or `claude/*` branch.
The place where a human notices a wrong branch moves from the push to the pull request, which is where the diff is read anyway.
A push to `main` is denied in every spelling the file can match, `git commit --amend` is denied because it rewrites a pushed commit, and `gh pr merge` sits on the `ask` list, so the named human still signs every merge.

`defaultMode` is `acceptEdits`, so file edits inside the repository do not prompt either.
The `Edit` and `Write` deny rules below still bind in that mode, so the generated and raw directories stay closed to hand edits.

A SessionStart hook, `.claude/hooks/session-start.sh`, builds `.venv/` from the pinned `requirements.txt` when it is missing and writes the test fixtures, so no setup command has to be typed into a terminal.
It writes only into git-ignored paths, leaves a hand-built `.venv/` alone, and never fails the session.

The deny list is the point of the file.

- `Edit` and `Write` are denied on `data/raw/**`, `data/derived/**`, `tables/**`, and `figures/**`.
- `git push --force`, `git push -f`, `git reset --hard`, and `git rebase` are denied outright.
- A direct push to `main` is denied, because feedback is resolved through a pull request and never by editing `main`.
- `git commit --amend`, `git clean`, `git branch -D`, branch deletion on the remote, `gh repo delete`, and `gh pr merge --admin` are denied, because each one destroys or bypasses something a human is meant to see.
- Reading `.env` files, `*.pem`, `*.key`, and the credential stores outside the repository (`~/.ssh`, `~/.aws`, `~/.config/gh`, `~/.netrc`, `~/.git-credentials`) is denied, so a credential never enters a transcript.
- `gh auth token`, `git commit --no-verify`, and any change to `core.hooksPath` are denied, and `gh label` and every `gh api` call that writes sit on the `ask` list.

The four directories are denied to the editing tools and not to the shell, and that asymmetry is deliberate.
An agent cannot hand-patch a number into a table, but `code/run_all.py` regenerates the same file through Python and is unaffected.
Three of the four hold generated output, so the rule being enforced there is that a generated file is written by the code that owns it, and `data/raw/` is denied for the opposite reason, because it is immutable input that nothing should write at all.

Three honest limits are worth stating.
A `Bash` deny rule matches the command text, so a command wrapped in an outer shell, an alias, or a script can evade it, which makes this a guardrail against the routine mistake rather than a sandbox against a determined bypass.
The directory rules are written with `**`, so the hand-written `README.md` inside `tables/` and `figures/` is caught along with the generated files, and editing one of those needs an explicit approval.

A permission file is also not a substitute for reading `CLAUDE.md`.
Most of what that document asks for is judgement, and judgement is precisely what no rule can encode.
The file makes the four cheapest mistakes impossible and leaves every expensive one to a human.

## The guards behind the deny list

A deny rule matches the text of a command, so `git -c core.hooksPath=/dev/null commit` slips past a rule written for `git config core.hooksPath`.
Two guards close that gap, and each one runs whether or not an agent is involved (issue #5).
Neither replaces CI, which repeats every check that matters on a machine the agent does not control.

`.claude/hooks/guard.py` is a `PreToolUse` hook, so Claude Code runs it before every shell command and refuses the command when the hook exits with code 2.
It refuses four things: skipping the git hooks, pointing git at other hooks, printing the GitHub token, and touching the `desk-reviewed` label that releases a high-risk pull request (issue #6).
It also refuses a GitHub comment that contains the phrase that starts the issue agent, and any command that may post a comment unless it is one plain `gh` command (issue #30).
It refuses to call or load the owner's merge helper, `scripts/admin/mergepr.zsh`, because the helper adds the label without naming it, so the label rule could not see it (issue #14).
It also refuses to set or clear `CLAUDECODE`, which the helper reads, while the helper itself relies first on a confirmation typed at a terminal, which an agent does not have.
It splits the command into shell words the way bash does, with quotes removed, so a quoted flag, an abbreviated option, or a command hidden in `bash -c` or a backtick is still seen.
It skips the body of a heredoc only when that body is text, such as a commit message or a file written with `cat`, and it reads a heredoc fed to a shell or to Python as commands.
It refuses text piped into a shell, because it cannot read what would run, and it refuses a command word built from a variable when the arguments look like a bypass.
Where it cannot read a command with confidence it refuses, so a flag inside a comment counts as a flag.
`scripts/tests/test_guard.py` holds the cases it must refuse, including the bypasses a security review found in its first version, and the look-alikes it must let through.

The files that are the guards protect themselves only partly.
Every edit to `.githooks/`, `.claude/hooks/`, `.claude/settings.json`, `scripts/checks/`, or a workflow asks first, even in `acceptEdits` mode, and nothing inside `.git/` may be edited at all.
A shell command can still rewrite any of them, so the risk-gate check of issue #6 classifies every such change as high risk, and CI repeats the checks on a machine no agent controls.

A reading of bash in Python will always differ from bash somewhere, and two security reviews of the first versions found several such differences.
The guard is therefore a guardrail against the routine mistake and not a boundary against a determined bypass, since a script file or an interpreter can still get past it.
The boundary is CI, which no local agent can skip, and that is the reason every local check in this repository has a twin in a workflow.

`.githooks/pre-commit` is a versioned git hook, and the SessionStart hook points git at its folder with `core.hooksPath`.
Git runs it for every commit, so it binds a person at the desk, an agent in a cloud session, and an agent on a GitHub runner alike.
It calls `scripts/checks/repo_hygiene.py --staged`, which refuses a file over 50 MB, a file whose name says it holds a credential, an undeclared nested repository, and new raw data unless the commit carries `ALLOW_RAW_DATA=1`.

The `secrets` workflow repeats the hygiene check on every committed file and scans the whole history with gitleaks.
Before the scan it plants a freshly generated token in a scratch folder and fails unless gitleaks finds it, because a scanner that reports nothing might simply not be looking.
Project MCP servers are not enabled wholesale (`enableAllProjectMcpServers` is `false`), so a server added to `.mcp.json` by a pull request does not start until a human approves it.
