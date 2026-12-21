---
description: Draft or revise a section in the house style, then run the style checker and report every rule that fired.
argument-hint: "[file and section, for example: manuscript.tex Results]"
---

Draft or revise the prose named in `$ARGUMENTS`, in the house style of this repository, and prove the result with the checker.

## Step 1: load the rules

Invoke the `write-carlos-style` skill, which reads `docs/style_guide_carlos.md` and states the procedure.
Read the guide itself rather than working from a summary, because the guide carries the exceptions and the worked before-and-after pairs.
Check the "Local variances" section first, since a recorded variance overrides the rule it varies.

## Step 2: read the target before you change it

Read the whole section you were asked to touch, plus the abstract, the introduction, and the conclusions.
Those three anchors are what the section has to support, and a revision that drifts from them is a defect the checker cannot see.
If `$ARGUMENTS` names no file, ask which section is meant rather than guessing.

## Step 3: write

Apply the nine hard rules and the nine craft rules of the guide.
Keep every piece of LaTeX machinery exactly as it stands: the math spans, the cross-references, the `\input{}` of a generated table, and the `\includegraphics{}` of a generated figure.
Change no number by hand, because the shipped documents carry literal values written by `code/tools/inline_estimates.py` and gated by `scripts/checks/inlined_numbers.py`.

If the section needs a number it does not already carry, name the macro in `tables/estimates.tex` that holds it and stop.
The number arrives by re-running `code/03_analyze.py` and then `code/tools/inline_estimates.py`, and never by typing.
A number typed into prose trips the provenance gate, which is exactly what that gate is for.

## Step 4: check

```
.venv/bin/python scripts/checks/style.py <the file you changed>
.venv/bin/python scripts/checks/run_all.py
```

The linter takes file paths and no other arguments.
An unrecognized flag is read as a filename, reported as missing, and the process exits 2 without checking anything.
Run the full suite as well, because the style rules are only one of its three gates.

## Step 5: report

Report every finding by file and line, split into what you fixed and what you left standing.
Give the reason for each finding you left, and never remove a check or a warning to make the report look clean.
Close by naming the craft rules a human still has to judge, because the checker protects a floor and the guide describes a ceiling.
