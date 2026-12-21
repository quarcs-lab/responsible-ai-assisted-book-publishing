<!--
A pull request is where a bounded, reviewable diff meets a human sign-off.
Keep the diff small: the logical steps of one issue and no more. Fill every box
honestly, because an unchecked box is information rather than a failure. A box
you did not actually verify is the one thing this template cannot survive.
New to this? docs/guide/issues-and-pull-requests.md walks through every step.
-->

## What this PR does
<!-- One paragraph: the WHY, not just the WHAT. -->

Closes #<issue-number>

## Risk class and lane
<!-- The risk-gate check decides the class and posts it on the pull request;
     preview it with `python3 scripts/checks/risk_gate.py classify`. LOW may be
     merged from a phone once every check is green. HIGH stays red until the
     owner reads it at a desk and adds the desk-reviewed label by hand. -->
- Risk class: LOW / HIGH
- Lane the work was done in:
  - [ ] Lane 1, the issue agent on GitHub (`@claude` on an issue)
  - [ ] Lane 2, a Claude Code session in the cloud
  - [ ] Lane 3, the work Mac by Remote Control
  - [ ] At a desk

## Commits in this PR
<!-- One line per logical step, so a reviewer can walk the story. -->
-

## Verification checklist (the five practices)
- [ ] **Trail-first.** The linked issue stated *how* this would be verified, and this PR delivers exactly that trail.
- [ ] **Reviewable diff.** Each commit is one logical step; the whole diff can be read in a few minutes.
- [ ] **Honest map.** `DECISIONS.md` / `LOG.md` match what the commits actually do; nothing is claimed that was not actually run.
- [ ] **Issue-driven.** This resolves a titled issue and references it with `#`.
- [ ] **No hand-typed numbers.** Every new number comes from `tables/*.tex`, a `tables/estimates.tex` macro, or `figures/*.pdf`. Values inlined into the prose were placed by `code/tools/inline_estimates.py` and carry a `% src:` comment.

## The merge gate (both must be green)
<!-- This is the tier that blocks. Paste the summary line each command printed. -->
- [ ] `pytest` reports green.
- [ ] `python scripts/checks/run_all.py` reports zero hard violations. Every warning was read and is either fixed or explained below.

Warnings left standing, and why:
<!-- e.g. "W2 on 11.0 twice: a dataset version, a cited constant." -->
-

## Reproducibility and the cache
<!-- Linux is the reference system (D-0025): the committed outputs are what the
     reproduce job writes. A stage reported "up to date" was skipped by the
     cache (D-0026), so it proves nothing about this change; CI always reruns
     every stage with --force. -->
- [ ] Not applicable: this PR changes no code, data, requirement or output.
- [ ] Every committed output under `tables/`, `figures/` and `data/clean/` came from:
  - [ ] the `reproduce-outputs` artifact of the `reproduce` job, or
  - [ ] a Linux run of `python code/run_all.py --force`.
- [ ] Local runs, and how many stages each reported as up to date:
- [ ] On a Mac, `python scripts/checks/compare_outputs.py` reports every output within tolerance, and a data file whose last digits a Mac rerun moved was restored rather than committed.
- [ ] If `data/STORE.lock` changed: every new file was uploaded with `code/tools/datastore.py push`, and `datastore.py verify --remote` passes.
- [ ] Every required check is green, `reproduce` among them, and the `paper-pdfs` artifact opens.

## Out-of-band tiers
<!-- These audit the pipeline and are not the pipeline. Tick what you ran; say
     plainly what you did not run. An unrun tier is not a passed tier. -->
- [ ] `scripts/audit/` (name each script run):
- [ ] `scripts/robustness/` (name each script run):
- [ ] `scripts/replication/run_replication.py`
- [ ] `scripts/submission/build_submission.py --check`
- [ ] Not applicable to this change, because:

## What a human still has to check by eye
<!-- No gate above catches any of these. -->
- [ ] The rendered PDF was read, not just the compile log. A float taller than the page is silently clipped and LaTeX issues no warning.
- [ ] Two or three numbers in the PDF were spot-checked back to `tables/estimates.tex`.
- [ ] Every new bibliography identifier was resolved. A correct-looking rendered citation proves nothing.
- [ ] Every paragraph the three-sentence gate passed was read, because the checker cannot tell support from repetition.
- [ ] Every gate reporting `SKIP` was understood. `config.JOURNAL` ships with every ceiling set to `None`, and a skipped gate has measured nothing.

## Reviewer sign-off
<!-- A named human approves the merge, never the agent. A computer cannot be held accountable.
     The owner merges with the button on GitHub, or with scripts/admin/mergepr.zsh in their own terminal. -->
Reviewer: @<github-handle>
