# The rubric this skill hands you

The condensed pass-and-fail rubric for the house style is `docs/writing-checklist.md`.
That file is the single source of truth for the gates, and this file only tells you where it is and how to work it.
Nothing is duplicated here on purpose, because a rubric copied into two places drifts and the copy is always the one someone reads.

## How to work it

Run the rubric on one section at a time, never on a whole document.
A section is the unit a human can hold in mind, and a document is not.
A section passes only when every box is ticked, and a box that cannot be ticked becomes an edit rather than a note.

The five gates, in the order `docs/writing-checklist.md` sets out:

- **Gate 0, the machine.** `scripts/checks/run_all.py` exits clean, and every warning has been read.
- **Gate 1, mechanics.** A human re-reads the hard rules, because the checker is a heuristic that flags candidates.
- **Gate 2, exhibits.** Every table and figure is a sandwich: the set-up before it, the result after it.
- **Gate 3, argument.** The section says something true, in the order that makes it easiest to believe.
- **Gate 4, length.** Checked last, and paid out of the methods and the results rather than the introduction and the conclusions.

## The two traps in the rubric

Gate 0 passing is necessary and never sufficient, which is the whole reason gates 1 to 4 exist in writing.
The three-sentence rule is the sharpest example: a paragraph that says one thing three times clears the machine and fails the rule.
Read every paragraph the machine passed, and ask whether the three sentences do three different jobs.

Gate 4 reports a skip rather than a pass while `config.JOURNAL` holds `None` for every ceiling, which it does by default in this template.
A skipped gate has measured nothing, so it can neither pass nor fail, and reading it as a pass is how an over-length manuscript reaches an editor.
Choose a journal and fill in the ceilings in `code/config.py` before you rely on that gate for anything.

## When a box cannot be ticked

An empty box is a finding, and a finding leaves the rubric through a GitHub issue.
Do not resolve it by editing the rule, and do not resolve it by editing the paper without a record.
Open the issue, reference it from the commit, and record the choice in `DECISIONS.md` when it had a defensible alternative.
