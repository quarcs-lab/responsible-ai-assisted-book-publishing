---
description: "Prove the submission folder has not drifted, then report the gate table and every remaining [FILL marker with its file and line."
argument-hint: "[optional: 'build' to rebuild the folder after the check reports drift]"
---

Report the state of `submission/` against the paper it is supposed to ship.

## Step 1: run the check first, always

```
.venv/bin/python scripts/submission/build_submission.py --check
```

Run this before you read any other file, and before you consider rebuilding anything.
The check asserts that every shipped paper file is a byte-identical copy of its source in this repository, and that the flattened `manuscript.tex` re-derives from the repository source byte for byte.
Everything else you could report is a statement about a package that may already have drifted, so a report written before this check is a report about nothing.

If the check reports drift, stop and say so.
Rebuild only when `$ARGUMENTS` says `build`, and never rebuild to make a failing check pass without first understanding what moved.
The submission folder is generated, so drift means either a source changed without a rebuild or somebody hand-edited a file that no human is meant to touch.

## Step 2: report the gate table

Report every line the check printed, in the order it printed them, under three headings.

- **Machine-checked gates.** The file count matched by sha256, and the byte-for-byte re-derivation of the flattened manuscript.
- **Journal gates.** Each one reports `PASS`, `FAIL`, or `SKIP`, together with what it measured.
- **Information lines.** The keyword count, the JEL count, and the number of tables and figures in the article.

Every ceiling in `code/config.py::JOURNAL` ships as `None` in this template, so every journal gate reports a skip.
A skipped gate has measured nothing and therefore cannot have passed, and reporting it as a pass is the single most expensive mistake this command exists to prevent.
Say `SKIP` in the report, in those letters, and name the ceiling that is missing.

## Step 3: report every remaining marker, with file and line

The check prints a placeholder count and writes the detail into `submission/SUBMISSION_CHECKLIST.md`.
Read that file and reproduce every unchecked box, each with its file, its line number, and the text of the line.
Confirm the list with a direct scan, so that a stale checklist cannot hide a marker that is still in the source.

```
grep -rn '\[FILL\|\[PENDING\|TODO\|FIXME' manuscript.tex appendix.tex submission/source/
```

Report the markers grouped by file, and count them.
A marker under `submission/source/` and the same marker in the file built from it are one blocker and not two, so say which is the original.
Every marker is something a human must supply, and none of them can be filled by an agent guessing at an address, an identifier, or a journal name.

## Step 4: name the trap in the exit codes

The two placeholder scans in this repository do not agree, and the difference is deliberate.

`scripts/submission/build_submission.py --check` reports the placeholder count and still exits zero, because its job is to prove the package matches the paper rather than to decide the paper is finished.
`scripts/checks/run_all.py --submission` exits non-zero on any `[PENDING]` or `[FILL]` in `manuscript.tex` or `appendix.tex`, because that is the gate that blocks a submission.
The two also read different file sets: the build scans everything shipped plus the hand-authored originals under `submission/source/`, while the prose suite reads only the two LaTeX documents.

So run both, and report both.

```
.venv/bin/python scripts/checks/run_all.py --submission
```

Never read a zero exit from the build check as permission to submit.
Report the exit code of each command next to the count it printed, and state which of the two is the blocking gate.

## Step 5: close with the human step

State plainly what remains for a person: filling every marker, reading the compiled PDF rather than the log, and confirming the upload compiles standalone.
The flattened manuscript is built to compile beside its figures with no directory in any path, and it carries its bibliography inline so that no `.bbl` is needed.
A named human signs the submission, because a computer can never be held accountable for what an editor receives.
