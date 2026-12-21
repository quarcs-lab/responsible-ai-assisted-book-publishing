---
name: write-carlos-style
description: "Write or revise shipped prose in the house style defined by docs/style_guide_carlos.md, then prove the result with scripts/checks/style.py. Invoke it before drafting or editing any prose that ships from this repository, including a manuscript section, an appendix section, a table note, a figure caption, a document under docs/, and an entry in DECISIONS.md or LOG.md. Invoke it also when the style checker reports a hard violation, when a reviewer asks for a style pass, and when prose written somewhere else is being brought into this repository."
---

# Write in the Carlos style

This skill turns `docs/style_guide_carlos.md` from a document into a procedure.
The guide remains the authority on every rule, and this skill only fixes the order in which the rules are applied and checked.
Work the four steps below in sequence, because prose that fails the mechanical rules will fail them again after an hour spent improving the argument.

## Step 1: read the guide, every time

Read `docs/style_guide_carlos.md` in full before you write a word.
Reading it again costs a minute, while writing three paragraphs from a half-remembered rule costs a revision pass.
Pay particular attention to the "Local variances" section, because a project may vary a rule and the variance is recorded there rather than in the rule itself.

This project records no variances at the time this skill was written.
If that section now carries a bullet, the bullet wins over the rule it varies.
Never assume the absence of a variance from memory, and never introduce one without the decision record that authorizes it.

## Step 2: write or revise, applying the rules

The guide states nine hard rules and nine craft rules.
The hard rules are mechanical and the checker gates them, so treat a hard rule as a constraint rather than a preference.
The craft rules are judgement calls that no checker can reach, which is exactly why the guide writes them down.

The hard rules, in compressed form, as a reminder and not as a replacement for the guide:

1. Short sentences, most under about 25 words and few over 30.
2. One sentence per line in the source, breaking only at sentence-final punctuation.
3. At least three sentences in every paragraph: a topic sentence, support, and a close.
4. No possessive apostrophe on a common noun, and the fixed statistical terms are kept.
5. No em dashes, with en dashes reserved for numeric ranges and two-name compounds.
6. No contractions anywhere, including headings and captions.
7. Every piece of LaTeX machinery preserved exactly as it is.
8. No inline bold in running prose, and surviving bold is structural only.
9. Decimals, units, and symbols as the guide specifies.

Two constraints from `CLAUDE.md` bind harder than any style rule, and they are worth restating here.
Never type a computed number into the prose, because the shipped documents carry literal values written by `code/tools/inline_estimates.py` and gated by `scripts/checks/inlined_numbers.py`.
Never invent a citation, a value, or a caveat to make a sentence land, because a sentence that needs an invention is a sentence that has outrun the evidence.

## Step 3: run the checker on what you changed

Run the linter on every file you touched, and then run the whole prose suite.
The linter takes file paths and nothing else, so pass the documents by name and pass no other argument.
An unrecognized argument is read as a filename, the run reports it as missing, and the process exits 2 without having checked anything.

```
.venv/bin/python scripts/checks/style.py manuscript.tex
.venv/bin/python scripts/checks/run_all.py
```

The suite runs three gates: the style rules, the inlined-number provenance, and the bibliography.
A hard violation exits non-zero and blocks a merge, while a warning reports and exits zero.
Add `--submission` only when the paper is about to leave the building, because that mode additionally fails on any surviving `[PENDING]` or `[FILL]` marker.

## Step 4: report what fired, honestly

Report every finding by file and line, grouped into what you fixed and what you left.
State the reason for each finding you left, and never silence a check to make a report look clean.
A warning you decided to keep is information for a human reviewer, and a warning you hid is a defect you have transferred to a referee.

The escape hatch for the three-sentence rule is a comment that carries a reason.
Write `% style: allow-short-paragraph <reason>` on or above the paragraph, and state the reason in the same comment.
A bare waiver with no reason is itself reported as a hard violation, because a waiver that explains nothing is not a waiver.

## What the checker cannot see

The linter is a heuristic that protects a floor, and the guide describes a ceiling.
Rule 3 is the clearest case: the checker counts sentences, but it cannot tell a topic sentence from a second supporting sentence, and it cannot tell a closing sentence from a repetition.
Three sentences that say the same thing three times pass the gate and fail the rule, so a human reads every paragraph the gate passes.

Finish by working the rubric in `assets/checklist.md`, one section at a time.
That file points at `docs/writing-checklist.md`, which carries the five gates in full and is the single source of truth for them.
A clean machine gate is necessary and never sufficient, and the sign-off belongs to a named human.
