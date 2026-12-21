# `scripts/` — the verification tooling

Everything that checks this project lives here, and the analysis pipeline itself
lives in `code/`.
The separation is deliberate.
A script that produces a number and a script that audits it should never be the
same script, because a bug in the first would then certify itself.

The tiers below differ in one respect that matters more than any other: whether
a human is allowed to merge while the tier is red.
Two tiers block a merge, and they run on every push.
Four tiers run out of band, on demand, and they exist to find the errors that a
blocking gate is too cheap to catch.

| Tier | Purpose | Run with | Blocks a merge |
|------|---------|----------|----------------|
| `tests/` | Pytest suites, plus a synthetic fixture world that runs the whole pipeline end to end without touching committed outputs | `pytest` | **Yes** |
| `checks/` | Prose gates over `manuscript.tex` and `appendix.tex`: style rules, hand-typed-number tripwires, bibliography validation | `python scripts/checks/run_all.py` | **Yes** |
| `audit/` | Independent re-derivation of the shipped numbers, and a trace from every macro back to the code that wrote it | `python scripts/audit/<script>.py` | No |
| `robustness/` | Alternative sample and design choices, run as separate arms rather than as the headline result | `python scripts/robustness/<script>.py` | No |
| `replication/` | A clean-room rebuild in a scratch directory, which answers whether the committed outputs regenerate from the raw input alone | `python scripts/replication/run_replication.py` | No |
| `submission/` | Assembly of the journal package from the artifacts the pipeline already produced | `python scripts/submission/build_submission.py` | No |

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

## The out-of-band tiers audit the pipeline, and they are not the pipeline

Nothing in `audit/`, `robustness/`, `replication/`, or `submission/` produces a
number that the paper reports.
Those directories read what `code/` produced and ask whether it holds up, which
is a different question from producing it.
If a number in `manuscript.tex` can only be traced to a script under `scripts/`,
that is a bug, and CLAUDE.md §8 is the rule it breaks.

The blocking tiers are cheap and shallow by design.
A test suite and a prose linter run in seconds, they run on every push, and they
catch the class of error that repeats: a renamed column, a hand-typed decimal, a
citation that names an entry nobody defined.
The out-of-band tiers are expensive and deep, they run when a human asks, and
they catch the class of error that a fast gate cannot see.

A green run of every tier is necessary and it is not sufficient.
The verification checklist in CLAUDE.md §9 is the last step, and a named human
performs it before merging.
A computer can never be held accountable, so a computer never signs the merge.

## Outside the tiers: `template/`

The folder `template/` checks nothing in the pipeline, and it is not a tier.
It holds `upgrade.py`, which brings a project made from an earlier template up to a newer version of the shared core, and the owner runs it from the template folder.
`docs/guide/upgrading-a-project.md` walks through it, and `.template/manifest.toml` says which files are shared and which belong to the project.
