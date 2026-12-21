# Issues and pull requests, from the first request to the merge

This guide is for anyone new to GitHub: a student, a research assistant, or a coauthor who has never opened a pull request.
It walks one piece of work from the request to the merged change, and it says what each screen and each check means.
No AI tool is needed to follow it, and nothing here can damage the project, because `main` accepts a change only through a pull request.

## The words you will meet

| Word | What it means here |
|---|---|
| Repository | The project: its code, data, paper and history, kept on GitHub. |
| `main` | The branch that holds the accepted version of everything. Nobody writes to it directly. |
| Branch | A separate line of work, named `issue-<number>-<slug>` or `claude/<slug>`, where a change is prepared. |
| Commit | One saved step on a branch, with a message that says what changed, why, and how it was checked. |
| Issue | A titled request: a task, a bug, a question from a referee. Every piece of work starts as one. |
| Pull request | The proposal to bring a branch into `main`. It shows the changes, runs the checks, and is where review happens. |
| Check | An automatic test that runs on every pull request and reports a green tick or a red cross. |
| Merge | Accepting a pull request into `main`. Only the owner of the project does it. |
| Label | A tag on an issue or a pull request, such as `needs-triage` or `desk-reviewed`. |

## Step 1: write an issue

Open the repository on GitHub, choose the Issues tab, and press New issue.
Two forms appear, because a blank issue is switched off: Research task, the full form, and Task from a phone, the short one.
Fill in the form, press Submit, and GitHub adds the label `needs-triage` so the owner knows a new request is waiting.

The Research task form asks for the context, what to do, and how the result should be checked.
That last field matters most, because it names the script that will produce the result, the file it will write, and what a person reruns to confirm it.
A request whose result cannot be checked is not ready to become work, and the form makes that visible before anyone starts.

The Task from a phone form asks only three things: what, why, and done when.
It exists so that the owner can write a request in a minute, and an agent then expands it into a full plan before it changes anything.
Use the full form whenever you are at a keyboard, because the trail you write down is the trail a reviewer will follow.

## Step 2: decide who does the work

A person can do the work on their own computer, which is the usual case for a student or a coauthor.
The owner can also ask Claude to do it on GitHub, by adding a comment to the issue that starts with `@claude`.
That comment works only for the accounts named in the repository variable `AGENT_TRIGGER_USERS`, and only on an issue that one of those accounts opened.

When Claude is asked, it first replies with a plan: what it will do, how the result will be checked, and which files it will touch.
It changes nothing until the owner replies `@claude go`, or replies with what to change in the plan.
It then works on a `claude/` branch, runs the same checks a person would, and posts a link that opens the pull request.

## Step 3: make the change on a branch

On your own computer, start from an up-to-date `main` and create a branch named after the issue:

```bash
git switch main
git pull --ff-only
git switch -c issue-14-guides
```

Make one logical step at a time, and commit each step with a message that ends with `Refs #14`, using your own issue number.
Before every commit, run the same two commands that gate a merge, so that a red check never surprises you later:

```bash
.venv/bin/python -m pytest
.venv/bin/python scripts/checks/run_all.py
```

Then send the branch to GitHub with `git push -u origin issue-14-guides`.
The first push of a branch prints a link that opens a pull request, and the repository page shows a banner offering the same.
A push to `main` is refused for everyone, so a mistake here cannot reach the accepted version.

## Step 4: open the pull request

Open the link, or press Compare and pull request on the repository page, and check that the pull request goes from your branch into `main`.
The description comes pre-filled from a template with boxes to tick, and each box you tick is a claim that you checked something.
Write `Closes #14`, with your issue number, so that the merge closes the issue on its own.

Tick only what you actually did, and say plainly what you did not do.
An unticked box is information for the reviewer, while a box ticked without checking is the one thing this workflow cannot survive.
The command `gh pr create` opens a pull request from a terminal, and it uses the same template.

## Step 5: read the checks

Within a minute the checks start, and each one ends with a green tick or a red cross at the bottom of the pull request.
Nine of them must be green before anything can merge, and the table says what each one proves.
Press Details beside a red cross to read what went wrong, and push a fix to the same branch to run the checks again.

| Check | What it proves |
|---|---|
| `tests` | The test suite passes on a clean Linux machine. |
| `checks` | The prose gates pass: house style, inlined numbers, references. |
| `build` | The paper and the appendix compile, and the PDFs are attached to the run as `paper-pdfs`. |
| `submission-check` | The `submission/` folder still matches the outputs it was built from. |
| `reproduce` | Rerunning the whole pipeline twice leaves every table, figure and data file byte for byte as committed. |
| `gitleaks` | No credential or key appears anywhere in the branch. |
| `hygiene` | No huge file, key file, nested repository or unannounced raw data was added. |
| `zizmor` | The workflow files have no known security mistake. |
| `risk-gate` | The change is low risk, or the owner has read it at a desk. See step 6. |

Two more checks report without blocking.
`pip-audit` warns when a pinned package has a known vulnerability, and `cloud-setup` runs only when the files of a cloud session change.
To read the compiled paper, open the `build` check, go to the summary of the run, and download `paper-pdfs` under Artifacts.

## Step 6: review, and the merge

The owner merges, and nobody else does: not a student, not a coauthor, and never an AI agent.
The `risk-gate` check sorts every pull request into one of two classes, and the class decides where the owner may merge it.
A low-risk change can be judged on a phone, while a high-risk change has to be read on a large screen.

| Class | What it covers | How it merges |
|---|---|---|
| Low | Documentation, `LOG.md`, `DECISIONS.md`, `README.md`, and prose edits to the paper that add or remove no number | From anywhere, once the checks are green |
| High | Everything else: code, data, tables, figures, scripts, workflows, agent settings, dependencies, the bibliography, and any line of the paper with a number | Only after the owner reads it at a desk and adds the label `desk-reviewed` |

On a high pull request, `risk-gate` stays red on purpose until the label is added, and it turns red again if anything is pushed after it.
The label counts only when a person listed in the repository variable `DESK_REVIEWERS` adds it, so neither a bot nor an agent can release the gate.
Once every check is green and every review conversation is marked resolved, the Merge pull request button becomes active, and it makes a merge commit.

At a desk the owner can merge from a terminal instead, with `mergepr 38`, or `mergepr 38 desk` for a high pull request that has been read.
The helper waits until the branch is level with `main`, shows the head commit, and asks for the number of the pull request before it adds the label or merges.
It then merges only the commit that was confirmed, and `scripts/admin/README.md` says how to install it and why it refuses to run without a terminal.

## Step 7: after the merge

GitHub closes the issue that the pull request named, and it deletes the merged branch on its own.
On your computer, return to `main` and bring it up to date, with `git switch main` followed by `git pull --ff-only`.
The story of the change now lives in three places that point to each other: the issue, the pull request, and the entry in `LOG.md`.

## When something goes wrong

A pull request that says the branch is out of date with the base branch needs the newest `main` merged into it.
Press Update branch on the pull request, or merge `main` into your branch on your computer and push again, and the checks then run once more.
Never force-push a branch that has already been pushed, because a reviewer may already be reading it, and an agent is refused a force-push in any case.

A merge button that stays grey usually means a check is still running, a check failed, or a review conversation is still open.
The box above the button names which, and a conversation is closed with the Resolve conversation button under it.
If `risk-gate` is the only red check on a high pull request, that is the gate waiting for the owner, not an error.

## Where the commands on this page were run

Every command above was run on the work Mac on 18 December 2026, on the branches of issues #13 and #14.
The two merge-gate commands reported 485 passed with 1 skipped, and 0 hard violations, on the branch of #13.
The check names and the classes of `risk-gate` were read from `.github/workflows/` and `scripts/checks/risk_gate.py` on the same day.
