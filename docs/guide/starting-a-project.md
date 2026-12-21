# Starting a project from this template

This guide is for the owner of a new project, or for a student starting a thesis with the owner.
It turns the template into a working repository in seven steps, and it says which of them only the owner can do.
The template ships a complete worked example, a study of the Solow model, which stays in place until step 6 replaces it.

## Step 1: create the repository

On the page of the template on GitHub, press Use this template, then Create a new repository.
Choose the organization as the owner, give the project a short name, and make it private.
The new repository receives the files of the template, and this guide assumes it receives none of its settings, which step 4 applies.

## Step 2: clone it and let the session hook set it up

Clone the repository to your computer and open the folder:

```bash
gh repo clone <organization>/<project>
cd <project>
```

Start Claude Code in the folder, and its session hook builds the pinned Python environment, writes the test fixtures, and points git at the versioned hooks.
Nothing has to be typed for that, and on a fresh clone of the template on the work Mac it took 23 seconds.
Without Claude Code, the same step is `bash .claude/hooks/session-start.sh`, run once from the project folder.

## Step 3: check that the example reproduces

Run the pipeline and the merge gate before you change anything, so that you know the starting point is sound:

```bash
.venv/bin/python code/run_all.py
.venv/bin/python -m pytest
```

On a fresh clone the first run takes about a minute, because every stage runs and nothing is cached yet.
On a Mac, `git status` then shows `data/clean/panel.parquet` as changed in its last digits, which is expected, so restore it with `git restore data/clean/panel.parquet`.
`caching-and-data.md` explains why the committed copy is the one Linux writes.

## Step 4: apply the GitHub settings

Only the owner does this step, in a terminal where `gh` is signed in as the owner.
The settings script prints every command before it runs it, and it changes only the steps you name.
Apply the ruleset last, because from then on nothing reaches `main` except through a pull request with every required check green.

```bash
bash scripts/admin/github_settings.sh plan
bash scripts/admin/github_settings.sh apply labels variables
bash scripts/admin/github_settings.sh apply merge actions dependabot
bash scripts/admin/github_settings.sh apply ruleset
bash scripts/admin/github_settings.sh check
```

The last command should report every line as ok.
`scripts/admin/README.md` says what each step changes and why, and the step `variables` sets `AGENT_TRIGGER_USERS` and `DESK_REVIEWERS` to your login.
Organization settings, such as two-factor authentication for every member, are outside the script and stay a decision of the owner.

## Step 5: set up the lanes you will use

Each lane of `working-from-anywhere.md` needs its own one-time setup, and only the owner does it.
Lane 1 needs the secret `CLAUDE_CODE_OAUTH_TOKEN` in the new repository, while the Claude GitHub App is already installed for every repository of the organization.
Lane 2 needs a cloud environment for the repository, following `scripts/cloud/README.md`, and lane 3 needs `bash scripts/mac/install.sh` run in the project folder on the work Mac.

## Step 6: replace the worked example

The section Adapting it to your own project in the top-level `README.md` lists what to replace, in order.
Start with the data and `code/config.py`, then the stages, then reset `DECISIONS.md` and `LOG.md` and rewrite section 1 of `CLAUDE.md`, and only then the paper.
Everything from section 2 of `CLAUDE.md` onward applies to any project, so keep it as it is.
Leave the shared core alone as well, the files that `.template/manifest.toml` lists as core, because a later template version replaces them only where they are unchanged.
When a shared file must differ in this project, list it in `.template/local.toml`, as `upgrading-a-project.md` explains, so the next upgrade leaves it alone on purpose.

Do the replacement through issues and pull requests, like every later change.
The first pull requests are large by nature, so split them by step, and let each one leave the pipeline and the tests passing.
A large input goes to the data store rather than into git, as `caching-and-data.md` describes.

## Step 7: open the first real issue

Write the first research question of the project as an issue with the Research task form.
From then on the loop of `README.md` in this folder applies: an issue, a branch, a pull request, the checks, and your merge.
`issues-and-pull-requests.md` is the guide to give a student or a coauthor who joins the project.

## Where the commands on this page were run

On 18 December 2026, `gh repo clone` copied the template into a scratch folder on the work Mac, where the session hook built Python 3.14.4 in 23 seconds and pointed git at `.githooks`.
`code/run_all.py` then ran all five stages in 57 seconds, and `git status` showed only `data/clean/panel.parquet` as changed.
Creating a repository and the `apply` steps were not run for this page, because each changes GitHub, while `plan` and `check` were run on this template the same day.
