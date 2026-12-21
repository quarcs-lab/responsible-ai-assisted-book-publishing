# `scripts/checks/` — the prose gates

These are the automated guards on everything the paper says, as opposed to
everything it computes.
They read `manuscript.tex`, `appendix.tex`, `references.bib`, and
`tables/estimates.tex`, and they block a merge when a hard rule is broken.
CI runs them on every push, and a human still reads the prose afterwards.

```bash
python scripts/checks/run_all.py                # exit 1 on any hard violation
python scripts/checks/run_all.py --submission   # additionally enforce config.JOURNAL
```

Each check also runs on its own, over any files you name:

```bash
python scripts/checks/style.py manuscript.tex appendix.tex
python scripts/checks/inlined_numbers.py manuscript.tex
python scripts/checks/references.py references.bib manuscript.tex
```

## `style.py` — the writing rules

Hard rules exit 1.
Warnings report and exit 0, because they flag a candidate rather than a defect.

| Code | Rule |
|------|------|
| H1 | One sentence per physical line. |
| H2 | No em dash, neither the character nor the ` -- ` form. |
| H3 | No contractions. |
| H4 | No possessive apostrophe on a common noun. |
| H5 | Every paragraph has at least three sentences. |
| W1 | A sentence runs longer than thirty words. |
| W2 | A decimal is typed in prose without a `% src:` comment vouching for it. |
| W3 | A `[PENDING]` placeholder survives. |

H5 is the rule with the most machinery behind it, because a paragraph is harder
to delimit than a line.
A paragraph is a run of consecutive prose lines, ended by a blank line, by a
structural macro, by a section heading, or by the end of the document.
Display math is transparent to it, so an equation does not split the argument
around it into two short halves.
Four things are exempt: the contents of a float or a list, the lead-in line that
runs into one, a line that carries no words once its macros are removed, and the
journal-mandated declaration sections named in `config.DECLARATION_PREFIXES`.

Anything else that is genuinely short says so in the source:

```latex
% style: allow-short-paragraph the epigraph is one sentence by design
```

The reason is required.
A waiver with no reason is itself a hard violation, because an escape hatch that
costs nothing to use stops meaning anything.

W2 deserves one note.
It skips exactly the values a `% src:` comment vouches for, and those are the
values `inlined_numbers.py` verifies against `tables/estimates.tex`.
Every other decimal still warns, which is where a hand-typed result shows up.

## `inlined_numbers.py` — provenance for literal numbers

CLAUDE.md §8 gets its guarantee from macro expansion: a number in the prose
cannot disagree with the pipeline, because the prose does not hold a number at
all.
A late revision is easier to read when the manuscript carries literal values
instead, and `code/tools/inline_estimates.py` performs that substitution while
annotating each line it edits:

```latex
The pooled elasticity is 1.212.  % src: betaPooledFullCommon=1.212
```

This check reads those annotations back and reports two failures.
E1 means the prose no longer holds the recorded value, which is a hand edit or a
typo.
E2 means the recorded value is no longer what the pipeline computes, or names a
macro that no longer exists, which is a stale number.
Either one exits 1, so the substitution is auditable rather than a hand-typed
number wearing a comment.

A document that still uses macros throughout passes trivially, because it has no
annotated lines to check.

## `references.py` — the bibliography

A bibliography is where an AI-assisted draft fails quietly.
A citation that compiles can still name an entry that does not exist, and an
entry that renders correctly can still carry an identifier nobody can resolve.
This check reads `references.bib` directly rather than trusting a rendered PDF.

| Code | Rule |
|------|------|
| R1 | A required field is missing for the entry type. |
| R2 | A DOI is dressed with a scheme or a `doi.org` prefix, or does not parse. |
| R3 | A key is cited in the prose but not defined in the bibliography. |
| R4 | The same key is defined twice. |
| W1 | An entry is defined but never cited. |
| W2 | A key does not follow the `firstauthorYYYY` convention. |
| W3 | An entry ends with a comma before its closing brace. |

The split between R and W is a judgement, and it is worth stating.
An R is something a reader cannot resolve, so it blocks a merge.
A W is a house convention, and BibTeX itself accepts the trailing comma of W3,
so it informs a human instead of stopping the work.
Move a rule across that line by editing the sets at the top of the file, and
never by silencing the output.

Resolving the identifier remains the human step.
A correct render proves nothing about the entry that produced it.

## The journal gates, and why they skip

`--submission` adds the checks that only matter when the paper leaves the
building.
It fails on any surviving `[PENDING]` or `[FILL]` marker, and it enforces every
ceiling in `code/config.py::JOURNAL`.

Every value in that dictionary is `None` in this template, by design.
A template cannot know which journal a project targets, and a plausible invented
ceiling would be worse than no ceiling at all, because the run would look clean
while measuring nothing.
So each gate whose ceiling is `None` prints `SKIP <gate> (no ceiling
configured)`, reports what it measured anyway where it can, and is counted
separately in the summary.

An unconfigured gate must never look like a satisfied one.
Fill in `JOURNAL` when you choose a target journal, and the same gates arm
themselves against real numbers.
The word count uses `texcount` when it is installed and warns rather than fails
when it is not, because a missing external tool is not evidence of a clean
manuscript.
