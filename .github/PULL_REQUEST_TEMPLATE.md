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
- [ ] **No hand-typed numbers.** Every computed number in a chapter is printed by a code cell of that chapter; a constant typed in prose is a cited one, with its waiver.

## The merge gate (both must be green)
<!-- This is the tier that blocks. Paste the summary line each command printed. -->
- [ ] `pytest` reports green.
- [ ] `python scripts/checks/run_all.py` reports zero hard violations. Every warning was read and is either fixed or explained below.

Warnings and SKIP lines left standing, and why:
<!-- A gate that reports SKIP has measured nothing; say why that is right here. -->
-

## Notebooks and the cache
<!-- Notebooks are executed locally in the environment pinned to Colab and
     committed with their outputs. CI does not re-execute them: it checks that
     each one is fresh, so a source, a data file or the environment lock that
     changed without a rebuild fails the merge gate. A stage reported
     "up to date" was skipped by the cache and proves nothing about this change. -->
- [ ] Not applicable: this PR changes no chapter source, data file, requirement or notebook.
- [ ] Every changed notebook was rebuilt and executed by `python code/run_all.py`, and the freshness check passes.
- [ ] Local runs, and how many stages each reported as up to date:
- [ ] If `data/STORE.lock` changed: every new file was uploaded with `code/tools/datastore.py push`, and `datastore.py verify --remote` passes.
- [ ] Every required check is green.

## What a human still has to check by eye
<!-- No gate above catches any of these. -->
- [ ] The rendered page was read in a browser, not just the render log: figures, sliders, callouts and math.
- [ ] Two or three numbers on the page were traced back to the code cell that prints them.
- [ ] Every decimal written inside math in a changed chapter is a parameter value or a cited constant, not a result typed by hand (the numbers gate does not read math).
- [ ] Every new bibliography identifier was resolved. A correct-looking rendered citation proves nothing.
- [ ] Every paragraph the three-sentence gate passed was read, because the checker cannot tell support from repetition.
- [ ] Every gate reporting `SKIP` was understood, because a skipped gate has measured nothing.

## Reviewer sign-off
<!-- A named human approves the merge, never the agent. A computer cannot be held accountable.
     The owner merges with the button on GitHub, or with scripts/admin/mergepr.zsh in their own terminal. -->
Reviewer: @<github-handle>
