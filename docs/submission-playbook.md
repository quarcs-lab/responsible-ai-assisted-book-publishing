# The submission playbook

This is the ordered path from a clean working tree to a journal upload.
Follow the steps in order, because each one assumes that the previous one passed, and a step repeated out of order proves nothing.
Nothing here is about writing the paper, which is finished before step 1 begins.

The playbook ends at an asymmetry worth stating at the start.
Everything up to the moment of upload is reproducible from the repository by anyone who clones it.
The file the submission system builds from the upload is not reproducible by anything in the repository, so it is archived rather than regenerated.

## Step 0: a clean tree

A submission starts from a state where every automated tier is green and the working tree is clean.
This is not a formality, because an uncommitted change at this point becomes a number in a submitted PDF that no commit explains.
Confirm all four of the following before going further.

- [ ] `.venv/bin/python code/run_all.py` completes, and `git status` is clean afterwards.
- [ ] `.venv/bin/python -m pytest` passes.
- [ ] `.venv/bin/python scripts/checks/run_all.py` passes.
- [ ] `latexmk -pdf manuscript.tex appendix.tex` compiles both documents without an unresolved reference.

Record the commit hash you are submitting from.
It is the only durable link between the PDF the editor reads and the code that produced its numbers.
Put it in `LOG.md` on the day of the upload.

## Step 1: choose the journal and switch the length gates on

The length machinery ships in this template, and the ceilings do not.
`config.JOURNAL` holds `None` for every limit, so `scripts/checks/run_all.py --submission` reports each length gate as skipped rather than passed.
That default is deliberate, because an unconfigured gate must never look like a satisfied one, and a gate that silently passes is worse than no gate at all.

Fill in the ceilings for the journal you actually chose, in one commit, with the source of each number in the commit body.
The keys are `name`, `body_words`, `abstract_words`, `keywords_max`, `jel_max`, `exhibits_max`, and `highlight_chars`.
Re-run the submission checks and confirm that every gate now reports a pass or a fail, and that none of them still reports as skipped.

One trap deserves naming before you trust a word count.
A counter that reads the LaTeX source sees a macro such as `\betaAbs` as a single token, while the compiled page shows a number that a journal counts as a word.
Count the compiled text, or expand the macros before counting, and treat any source-level count as a lower bound.

`config.DECLARATION_PREFIXES` names the sections that a body count excludes, because a journal counts the argument and not the declarations appended after it.
The default list covers funding, declarations, data availability, acknowledgements, and appendices.
Extend it deliberately if your target journal counts differently, and record the change in `DECISIONS.md`.

## Step 2: scan for placeholders

A placeholder that reaches an editor is the cheapest possible way to lose a submission.
The two markers this repository uses are `[FILL` for prose a human still owes and `[PENDING` for a number the pipeline has not yet produced.
Both are deliberately ugly and deliberately greppable, so that neither can be mistaken for content.

```
grep -rn "\[FILL\|\[PENDING\|TODO\|XXX" manuscript.tex appendix.tex tables/ figures/
```

The prose checks in `scripts/checks` run this scan as a gate, and running it by hand costs nothing and confirms the gate is wired to the files you are actually submitting.
Check the compiled PDFs as well as the sources, because a marker inside a generated table reaches the page without ever appearing in `manuscript.tex`.
A `[PENDING]` macro in `tables/estimates.tex` means the analysis is unfinished, so treat it as a blocker rather than a formatting issue.

## Step 3: the self-referee pass

Read the compiled PDFs as a referee would, using only what an ordinary referee could see.
Work from `docs/templates/self-referee.md`, and write the report from the two compiled files alone, without consulting the code, the data, or the project documentation.
That restriction is the whole value of the exercise, because it finds the objections a reader can reach and you cannot unsee.

Tag every point `[BLOCKING]`, `[STRONGLY ADVISED]`, or `[OPTIONAL]`, and give every point a remedy.
Fix every blocking point before uploading, and decide each strongly advised point explicitly rather than by running out of time.
The report does not edit the paper: each accepted point becomes a GitHub issue, and the issue is resolved on a branch through a pull request that a human merges.

The template ships a filled example in `docs/examples/`, a review of its own worked example on Solow convergence.
It raises the points a referee in that literature actually would, which is the standard to hold your own report to.
Read it before writing your own, because the useful failure mode is being too gentle rather than too harsh.

## Step 4: assemble the flattened upload

A submission system does not accept a repository, and it does not accept a directory tree.
It accepts a flat set of files that must compile with no subdirectories, which means `\input{tables/tab2.tex}` becomes `\input{tab2.tex}` and `\includegraphics{figures/fig1_main.pdf}` becomes `\includegraphics{fig1_main.pdf}`.
`scripts/submission/build_submission.py` performs that rewrite and assembles the `submission/` directory, so the flattened manuscript is a generated file and never a hand-edited one.

```
.venv/bin/python scripts/submission/build_submission.py            assemble
.venv/bin/python scripts/submission/build_submission.py --compile  assemble and build the PDFs
.venv/bin/python scripts/submission/build_submission.py --check    read-only, writes nothing
```

Three rules keep the flattened package honest.
Nothing in the package is hand-edited, because every paper file is a byte-identical copy of its source in the repository and the assembler asserts that by hash on every run.
The check mode re-derives the package and proves that what is on disk matches what the current source would produce.
The package compiles in isolation, in an empty directory, with no access to the repository.

The one exception is the directory that holds the artifact originals you do edit.
Keep it clearly separated from the generated output, and treat everything else in the package as regenerable.
If you find yourself editing a generated file, the correct fix is to change the generator and re-run it.

- [ ] The flattened package compiles in an empty temporary directory.
- [ ] The check mode of the assembler reports no drift between the package and the repository.
- [ ] Every figure and table in the compiled package is the one the pipeline emitted, at the same digits.
- [ ] The title, the author list, and the keywords match between the article and any appendix.

## Step 5: upload, then record what was uploaded

Upload the flattened files, and keep the submission system open while you check what it built.
Most systems compile the upload themselves and produce a single PDF that becomes the item of record, which is the file the editor and the referees will read.
Read that PDF page by page before you approve it, because a float that clips or a table that overflows is visible only there.

Archive the built PDF in the repository, in a directory reserved for it, and commit it with the item identifier the system assigned.
Record in `LOG.md` the date, the identifier, the commit hash from step 0, and any field where what you typed into the submission form differs from what the manuscript says.
Keyword lists and author affiliations drift between the form and the paper more often than anyone expects, and the record is what lets a later revision find the difference.

## The asymmetry, stated plainly

Everything before the upload is reproducible.
A reader with the repository can rebuild the panel, the tables, the figures, and both PDFs from the raw input with one command, and the merge gate proves that the committed outputs match the code.
That property is what the whole repository is built to maintain.

The PDF that the submission system builds is not reproducible from the repository.
It was compiled by a service you do not control, from a flattened copy, with its own LaTeX distribution and its own class file, and nothing here can regenerate it byte for byte.
It is therefore archived as a record rather than rebuilt as an output, and it is the file to work from if a revision is requested.

Treat that archived PDF as read-only evidence of what the editor saw.
Never regenerate it, never overwrite it, and never let a build step delete it.
When a referee report arrives, the archived PDF and the recorded commit hash together tell you exactly what was reviewed.
