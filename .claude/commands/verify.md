---
description: Run the merge gate and the out-of-band tiers, then report what passed, what failed, and what a human still has to check by eye.
argument-hint: "[optional: 'quick' to skip the slow robustness grid]"
---

Run the verification tiers defined in `CLAUDE.md` section 9, and report the result honestly.

## Tier 1: the pipeline

```
.venv/bin/python code/run_all.py
git status --short
```

This rebuilds every table, every macro, and every figure from `data/raw/`, and the hard gates in `code/02_validate.py` fail it on a bad panel.
The second command is the real assertion: the committed outputs and the regenerated outputs must be identical, so a dirty tree after a run is a finding.
Run the pipeline twice when you have time, because byte stability across runs is engineered rather than hoped for and a second run is what proves it.

## Tier 2: the merge gate

```
.venv/bin/python -m pytest -q
.venv/bin/python scripts/checks/run_all.py
```

Both must be green, and either one failing blocks the merge.
The test suite runs against a synthetic fixture world with the answers planted, so it can tell a correct pipeline from a merely unchanged one.
The prose suite runs three gates: the style rules, the provenance of every inlined number, and the bibliography.

Read the prose report rather than only its exit code.
A hard violation exits non-zero, while a warning reports and exits zero, and a warning left unread is a defect handed to a referee.
Report the counts of hard violations, warnings, annotated number lines, and reference findings separately.

## Tier 3: out of band

These audit the pipeline and are not the pipeline, so none of them runs inside `code/run_all.py`.
Each writes only into a git-ignored tree, and each asserts that the committed outputs are unchanged before and after it runs.
Run them deliberately, and record the outcome in `LOG.md`.

Run each script that `scripts/audit/README.md` and `scripts/robustness/README.md` list, one command per script, then the replication and the submission check:

```
.venv/bin/python scripts/audit/<script>.py
.venv/bin/python scripts/robustness/<script>.py
.venv/bin/python scripts/replication/run_replication.py
.venv/bin/python scripts/submission/build_submission.py --check
```

Pass `--quick` to a robustness script that offers it when `$ARGUMENTS` says `quick`, and say in the report that the grid was shortened.
The control arm of a robustness script is the load-bearing one: it must reproduce every committed macro character for character, or nothing the other arms report can be believed.
The audit scripts matter for the same reason in a different place, because they re-derive the estimates through code that the pipeline does not share.

## What to report

Report each tier separately, and for each command give the exit code and the one line that summarizes what it measured.
Never report a tier as passed because it printed nothing, and never report a skipped step as a passed step.
Name every command you did not run, and say why.

Pay particular attention to the word `SKIP`.
Every ceiling in `config.JOURNAL` ships as `None` in this template, so every journal gate reports a skip and measures nothing.
A skipped gate cannot pass, and reading it as a pass is how an over-length manuscript reaches an editor.

## What a human still has to check by eye

No command below can be run by an agent, and each one catches a defect that every gate above will pass.

- **Read the rendered PDF, not the log.** A float taller than the page is silently clipped and LaTeX issues no warning.
- **Look for a stray trailing `%`.** It swallows the line break after it, and the compile succeeds.
- **Spot-check two or three numbers in the PDF.** Each must trace to a `% src:` comment and from there to `tables/estimates.tex`.
- **Resolve every new bibliography identifier.** A correct-looking rendered citation proves nothing, because the renderer prints whatever it is given.
- **Read every paragraph the three-sentence gate passed.** The checker counts sentences and cannot tell support from repetition.
- **Compare the commits against `DECISIONS.md` and `LOG.md`.** The two files are a map to verify and never proof that the work is correct.
- **Confirm the reviewer is a named human.** A computer can never be held accountable, so a person signs the merge.
