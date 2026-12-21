---
description: Find every paragraph under three sentences, propose a concrete third sentence from numbers already present, and list the existing short-paragraph waivers.
argument-hint: "[optional file list, default: manuscript.tex appendix.tex]"
---

Audit the shipped prose for the three-sentence rule, and hand a human a concrete edit for every paragraph that fails it.

## Step 1: run the checker

```
.venv/bin/python scripts/checks/style.py manuscript.tex appendix.tex
```

Use the files named in `$ARGUMENTS` instead, when the command was given any.
The rule reports as `H5`, and the message states the paragraph start line, the sentence count, and the line count.
Capture every `H5` line before you write anything, because the audit is a report over the whole document rather than a fix applied one paragraph at a time.

## Step 2: propose a third sentence for each finding

For every `H5` finding, read the paragraph and the two paragraphs around it, then propose one concrete sentence that completes it.
The proposal must be a full sentence in the house style, ready to paste, and not a description of what a sentence might say.
State the line it would follow, so a human can apply it without hunting.

The hard constraint on the proposal is where its content may come from.
Draw every number from the surrounding text, from the exhibit the paragraph discusses, or from a macro already defined in `tables/estimates.tex`.
Never invent a number, never round one differently from the way the page already prints it, and never assert a comparison the paper has not established.

A proposal that would introduce a number the page does not already carry is not a proposal you may write out.
Name the macro in `tables/estimates.tex` that holds the value, and say that the sentence needs `code/tools/inline_estimates.py` to place it.
Typing the value directly trips `scripts/checks/inlined_numbers.py`, which is the gate that keeps the prose and the pipeline honest.

When a paragraph carries no number that can close it, say so plainly.
Offer a structural sentence that lands the point already made, or recommend a waiver with its reason.
Never pad a paragraph to three sentences by restating the first one, because three sentences that say one thing pass the machine and fail the rule.

## Step 3: list the existing waivers

```
grep -n 'style: allow-short-paragraph' manuscript.tex appendix.tex
```

Print every hit with its file, its line, and the reason recorded in the comment.
For each one, read the paragraph it waives and say whether the reason still holds, because a waiver written for a draft that has since been rewritten is a suppression nobody is watching.
Report a waiver whose reason no longer applies as a finding of its own.

Two facts make this list worth printing even when it is empty.
A waiver carrying no reason is reported by the checker as a hard violation, so a silent waiver cannot exist.
At the time this command was written the two shipped documents carried no waivers at all, so any hit is new and deserves a reading.

## Step 4: report

Present the audit as a table: file, line, sentence count, the proposed sentence, and the source of every number in it.
Follow it with the waiver list and the verdict on each waiver.
Close with the count of findings you could not close from numbers already on the page, since that count is the real size of the work.

Apply nothing without being asked.
This command produces a report, and a human decides which proposals become edits.
