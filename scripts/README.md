# `scripts/` — the verification tooling

Everything that checks this book lives here, and the pipeline that builds the book lives in `code/`.
The separation is deliberate.
A script that produces a page and a script that checks it should never be the same script, because a bug in the first would then certify itself.

Two tiers block a merge, and they run on every push.
They are cheap and shallow by design, and they catch the class of error that repeats: a renamed file, a hand-typed number, a citation that names an entry nobody defined.
A green run of both is necessary and it is not sufficient, so a named human still performs the checklist in CLAUDE.md §9 before merging.

| Tier | Purpose | Run with | Blocks a merge |
|------|---------|----------|----------------|
| `tests/` | Pytest suites for the gates, the guards, the hooks and the pipeline tools | `pytest` | **Yes** |
| `checks/` | Prose gates over the chapter sources under `src/`: style rules and bibliography validation | `python scripts/checks/run_all.py` | **Yes** |

## Outside the tiers: `cloud/`

The folder `cloud/` checks nothing, and it is not a tier.
It holds the setup script for a Claude Code cloud environment, which installs the pinned Python on a fresh machine.
Its own README lists the settings the owner enters once, and `.github/workflows/cloud-setup.yml` proves the script on a fresh runner.

## Outside the tiers: `mac/`

The folder `mac/` checks nothing, and it is not a tier.
It holds the launchd agent that keeps a Remote Control session alive on the work Mac, with an installer and an uninstaller that the owner runs.
Its own README explains the setup, and both scripts print every command with `--dry-run` before they change anything.

## Outside the tiers: `admin/`

The folder `admin/` checks nothing in the pipeline, and it is not a tier.
It holds the script that applies the GitHub settings of a project, such as the ruleset on `main` and the Actions permissions, one step at a time that the owner names.
Its own README lists every step with its reason, and the script prints each command with `plan` before anything changes.

## Outside the tiers: `status/`

The folder `status/` checks nothing in the pipeline, and it is not a tier.
It holds the daily digest that a scheduled workflow posts as one comment on a pinned issue, so the owner can see open pull requests from a phone.
For each one it shows the risk class and the checks that failed or are still running.
The digest reads GitHub and writes nothing to the repository.

## Outside the tiers: `template/`

The folder `template/` checks nothing in the pipeline, and it is not a tier.
It holds `upgrade.py`, which brings a book made from an earlier version of this template up to a newer version of the shared core, and the owner runs it from the template folder.
`docs/guide/upgrading-a-project.md` walks through it, and `.template/manifest.toml` says which files are shared and which belong to the book.
