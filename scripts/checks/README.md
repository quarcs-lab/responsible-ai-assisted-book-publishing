# `scripts/checks/` — the prose gates

These are the automated guards on everything the book says, as opposed to everything it computes.
They read the chapter sources under `src/` and `references.bib`, and they block a merge when a hard rule is broken.
CI runs them on every push, and a human still reads the prose afterwards.

```bash
python scripts/checks/run_all.py             # exit 1 on any hard violation
python scripts/checks/run_all.py --publish   # additionally fail on a [PENDING] or [FILL] marker
```

A gate with nothing to read prints `SKIP`, never a clean result.
Before the first chapter exists, the style gate and the placeholder gate both skip, and the bibliography gate skips until `references.bib` exists.
An unconfigured gate must never look like a satisfied one.

The chapter gates arrive with step 5 of issue #1.
They teach `style.py` to read a `.qmd` chapter, with exemptions for book elements, and they add a gate on hand-typed numbers in prose, a freshness check on the notebooks, and the optional source-note and overlap checks for a book that follows a copyrighted textbook.
Until then `style.py` and `references.py` still read LaTeX, which no file of this repository holds.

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
| W2 | A decimal is typed in prose. |
| W3 | A `[PENDING]` placeholder survives. |

Anything that is genuinely short says so in the source, with a reason.
A waiver with no reason is itself a hard violation, because an escape hatch that costs nothing to use stops meaning anything.

## `references.py` — the bibliography

A bibliography is where an AI-assisted draft fails quietly.
A citation that renders can still name an entry that does not exist, and an entry that renders correctly can still carry an identifier nobody can resolve.
This check reads `references.bib` directly rather than trusting a rendered page.

| Code | Rule |
|------|------|
| R1 | A required field is missing for the entry type. |
| R2 | A DOI is dressed with a scheme or a `doi.org` prefix, or does not parse. |
| R3 | A key is cited in the prose but not defined in the bibliography. |
| R4 | The same key is defined twice. |
| W1 | An entry is defined but never cited. |
| W2 | A key does not follow the `firstauthorYYYY` convention. |
| W3 | An entry ends with a comma before its closing brace. |

An R is something a reader cannot resolve, so it blocks a merge.
A W is a house convention, so it informs a human instead of stopping the work.
Move a rule across that line by editing the sets at the top of the file, and never by silencing the output.

Resolving the identifier remains the human step.
A correct render proves nothing about the entry that produced it.

## `risk_gate.py`, `repo_hygiene.py` — the repository guards

These two read no prose.
`risk_gate.py` classifies a pull request as low or high risk and holds a high one until the owner adds the `desk-reviewed` label, and `repo_hygiene.py` refuses huge files, key files, nested repositories and unannounced raw data.
Both run in their own workflows, and their docstrings state every rule.
