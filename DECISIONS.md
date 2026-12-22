# DECISIONS.md — Methodological Decision Log

Append **one entry per methodological choice that has a defensible alternative**
(sample, variable construction, estimator, controls, a cleaning rule). This file
answers *why the analysis is the way it is*. It is a **map for a human to
verify**, not proof that a choice is correct (see `CLAUDE.md` §6).

Newest entries at the bottom. **Never rewrite history** — if a later decision
overturns an earlier one, add a new entry and mark the old one *Superseded*.

---

## Entry template (copy this)

```text
## D-000N: <short title of the decision>

- **Date:** YYYY-MM-DD
- **Status:** Proposed | Accepted | Superseded by D-000M
- **Decision:** <what was chosen, in one sentence>
- **Context / question:** <the fork in the road this resolves>
- **Alternatives rejected:**
  - <alternative A> — <why not>
  - <alternative B> — <why not>
- **Rationale:** <why this choice, given the question>
- **Confidence:** High | Medium | Low — <what evidence would change it>
- **Trail:** commit <sha>, issue #<N>, PR #<M>, script `code/<file>.py`
```

---

<!-- Decisions are appended below as the analysis develops. -->

## D-0001: The book template is an independent fork of research-102 at 2efee8b, with fresh history

- **Date:** 2026-12-21
- **Status:** Accepted
- **Decision:** This repository starts as a separate template for open books, whose first commit imports the governance core of `quarcs-lab/responsible-ai-assisted-research-102` at commit `2efee8b` byte for byte and carries none of its 158 earlier commits.
  From here on the core evolves on its own, and an improvement made in research-102 reaches this template only when someone ports it by hand.
- **Context / question:** The owner wants the verification machinery of the research template for publishing open, AI-assisted books modelled on the Macro 102 book, whose shape differs from a single article.
  That book is a Quarto book of notebooks, written in a private authoring repository and published through two public sites.
  The question was whether the book should live beside the article in one template, inherit the core through `scripts/template/upgrade.py`, or stand alone.
- **Alternatives rejected:**
  - One template with an article mode and a book mode: every gate, workflow and guide would carry both pipelines, and every change would have to be checked against both.
  - An article template with a book as a companion output: it keeps the article as the main product, while the owner wants the book to be the product.
  - A shared core pulled from research-102 with `upgrade.py`: the book core must rename article files in the gates, the workflows and the guides, and every such edit would surface as a conflict on each upgrade.
  - Keeping the 158 commits of research-102: that history describes a Solow study this repository no longer holds, and it stays intact in research-102 itself.
- **Rationale:** A fork lets the gates and the guides name book files directly, and starting from the exact core of a known commit means the first diff a reviewer reads is the conversion itself.
  The import was checked blob by blob, and all 103 staged files have the same git blob identifier as the matching path in research-102 at `2efee8b`.
  The article files and the old history were moved outside the repository, to `../responsible-ai-assisted-book-publishing.article-backup/` and `../responsible-ai-assisted-book-publishing.git-backup`, rather than deleted.
- **Confidence:** Medium.
  The cost of the fork is drift, and porting by hand becomes a burden if research-102 keeps changing parts of its core that a book project also needs.
  If that happens, a shared core layer between the two templates deserves a second look.
- **Trail:** this commit, the initial import, which holds every path that `.template/manifest.toml` names as core, core-marked or advise, plus `LICENSE`, `requirements.txt` and `data/STORE.lock`.
  The conversion plan follows in a tracking issue, filed once the GitHub repository exists.

## D-0002: The article machinery and its out-of-band tiers are removed, not adapted or archived

- **Date:** 2026-12-21
- **Status:** Accepted
- **Decision:** The book template keeps none of the article machinery: the journal gates, the number macros and their gate, the submission package, the replication package, and the audit, robustness, replication and submission tiers are all removed.
  Its verification rests on the pipeline, the merge gate and the human checklist, and the book gates arrive with the later steps of issue #1.
- **Context / question:** The imported core carried tools that read `manuscript.tex`, `tables/estimates.tex` and `data/clean/`, plus four out-of-band tiers built to re-derive regression estimates.
  A book of notebooks has no such estimates, so each piece had to be adapted to books, kept for reference, or removed.
- **Alternatives rejected:**
  - Adapting the tiers into book checks, such as an independent re-execution of every notebook as an audit: the owner chose freshness hashes as the reproducibility check, and a second execution path would need its own environment and upkeep for a guarantee the owner did not ask for.
  - Keeping the article material in an `examples/article/` folder: code that no gate runs and no test imports decays without anyone noticing, and the full article stays available in research-102 and in the backup folder beside this one.
- **Rationale:** Every file left in the template is either run by a gate or tested by one, so nothing in it can drift silently.
  The removal also takes three checks out of the required set on `main` (`build`, `submission-check` and `reproduce`), and the book site render returns as a new `build` job once there is a site to render.
- **Confidence:** Medium.
  A book that carries heavy empirical results, where a wrong estimate in a notebook would matter as much as in a paper, may want an audit tier again, and that would be the evidence to revisit this choice.
- **Trail:** issue #2 and its pull request; `code/run_all.py`, `scripts/checks/run_all.py`, `.github/workflows/build-book.yml`, `.github/rulesets/main.json`.

## D-0003: One book.yml, validated strictly, is the single source of the facts about the book

- **Date:** 2026-12-21
- **Status:** Accepted
- **Decision:** The identity, licenses, public repositories, table of contents, home-page languages and guard switch of a book live in one file, `book.yml`, which `code/book.py` validates with hand-written rules that refuse unknown keys and report every problem at once.
- **Context / question:** Macro 102 spreads these facts over `site.json`, the Quarto configuration and several skill files, so a renamed repository or a new chapter had to be typed in more than one place.
  The template needed one place to type them and a way to catch a malformed entry before a tool acts on it.
- **Alternatives rejected:**
  - Making the Quarto configuration (`_quarto.yml`) the source: it is written for one public site, it cannot hold the hub, the sibling checkouts or the guard switch without keys Quarto does not know, and the site configuration is generated from `book.yml` in step 6 instead.
  - Validating with a JSON Schema library: it would add a dependency to the tooling environment, and its error messages name schema paths rather than telling an author which line of `book.yml` to fix.
  - Ignoring unknown keys, as most loaders do: a misspelt `langauges:` would then be read as absent, and the book would lose its translations without any message.
- **Rationale:** A fact typed once cannot disagree with itself, and a loader that lists every problem on the first run keeps a fix to one edit.
  The same step replaced the tooling environment, which still pinned the analysis stack of the Solow study, with the four packages the book tools use (`pyyaml`, `nbformat`, `nbclient`, `pytest`).
- **Confidence:** High.
  A book that needs a second table of contents, such as one per translated edition, would be the evidence to revisit the shape of the file.
- **Trail:** issue #4; `book.yml`, `code/book.py`, `scripts/tests/test_book.py`, `requirements.in`.

## D-0004: Notebooks execute in a second environment pinned to the package list Google publishes for Colab

- **Date:** 2026-12-21
- **Status:** Accepted
- **Decision:** Chapter notebooks execute in `.venv-nb/`, whose direct packages are pinned to the versions in `googlecolab/backend-info` at a recorded commit, whose other packages are constrained to the same Colab freeze, and whose Python matches Colab to the minor version.
- **Context / question:** A reader runs a notebook in Colab, and the outputs saved in the book should be what that reader sees.
  The tooling runs on Python 3.14 with current packages, and Colab runs Python 3.13 with older ones (pandas 2.2.3, ipywidgets 7.7.1, ipython 7.34.0 at commit `443fd747`, 2026-12-17).
- **Alternatives rejected:**
  - One environment for the tooling and the notebooks: the saved outputs would come from package versions no reader has, and a pandas or plotly change between the two would show up as a notebook that prints one thing in the book and another in Colab.
  - Pinning only the direct packages and letting the rest resolve freely: the widget stack (ipython, traitlets, jupyter_client, widgetsnbextension) would then differ from Colab, and that stack decides whether a slider works.
  - Reading the versions only from a live Colab session through a browser: a script cannot repeat that, while a commit of the published list can be fetched again by anyone; the live probe stays as a human check (`nbenv.py probe` and `compare`).
  - Making the audit of the notebook lock advisory only: every new advisory would then pass unseen, so the audit blocks and names its single exception, PYSEC-2023-17 in ipython 7.34.0, which needs Windows, a Python without ctypes and untrusted input.
- **Rationale:** The saved outputs are part of the text of the book, so they should come from the runtime the reader has.
  A recorded commit makes the pins reproducible and reviewable: `pin` rewrites them from it, and `check` fails when the pins, the lock, the constraints or a built environment disagree.
- **Confidence:** Medium.
  The published list warns that it can lag the live runtime, and the local Python is 3.13.11 against Colab's 3.13.18; a `compare` run against a live Colab session that shows a different package version would be the evidence to revisit the source of the pins.
- **Trail:** issue #7; `code/tools/nbenv.py`, `env/colab.json`, `env/colab-constraints.txt`, `requirements-notebook.in`, `requirements-notebook.txt`, `.github/workflows/supply-chain.yml`, `scripts/tests/test_nbenv.py`.

## D-0005: Each chapter is executed on its own, reads its data from disk first, and records what it was executed from

- **Date:** 2026-12-21
- **Status:** Accepted
- **Decision:** The pipeline builds and executes each chapter as its own cached stage, with the book folder as working directory, and stores in every executed notebook the hashes of its source, the token values from `book.yml`, its data files (README files excepted), the notebook lock and the pipeline code; a chapter reads a data file from `data/<nn>/` when it is on disk and from the public repository otherwise.
- **Context / question:** CI never executes a notebook (the owner chose freshness hashes over re-execution), so the saved outputs need a record that says what produced them, and the record has to be exact enough to catch a stale output without flagging edits that cannot change one.
  Macro 102 executed in an empty folder and read every data file from GitHub, so a chapter could only be executed after its data was published.
- **Alternatives rejected:**
  - Hashing the outputs instead of the inputs: Plotly gives every figure a random identifier, so two executions of the same notebook never write the same bytes.
  - Leaving the pipeline code out of the record: a change to how notebooks are shaped (a cleared output, a stripped script) would then reach no committed notebook until each happened to be re-executed.
  - Hashing all of `book.yml`: a new title or author would make every notebook stale, while only the values its tokens use can change a cell.
  - Reading data from GitHub only, as Macro 102 did: a data change could not be executed and checked before it was published, which puts an unverified file on a public site.
  - A helper package such as `bookdata` installed in the notebook environment: Colab does not have it, and a reader must be able to press Run all without installing anything, so the helper is six lines in the setup cell of each chapter.
  - One stage for all chapters: editing one chapter would re-execute the whole book.
- **Rationale:** The record names each part that moved, so a stale notebook says why, and the freshness gate in CI can check it without a kernel.
  Reading from disk first makes the pipeline work offline and before publishing, and the same cell still works in Colab.
- **Confidence:** Medium.
  A chapter whose outputs depend on something outside the record, such as a live web download inside a cell, would be the evidence that the record needs another part.
- **Trail:** issue #9; `code/freshness.py`, `code/03_execute.py`, `code/04_validate.py`, `code/run_all.py`, `scripts/tests/fixtures/book/src/ch01-alpha.qmd` (the data helper), `scripts/tests/test_execute_validate.py`.

## D-0006: The chapter gates read Quarto Markdown, refuse every digit typed into prose, and check notebooks by their record

- **Date:** 2026-12-21
- **Status:** Accepted
- **Decision:** The merge gate reads the chapter sources and the committed notebooks, and it executes nothing.
  The house style applies to chapter prose, with exemptions for the short pieces a book is made of.
  A digit in prose fails unless an allowlist covers it or the line cites its source.
  The notebook rules of stage 04 run in CI on the committed notebooks.
  The copyright guard, source notes and text overlap, runs only when `companion_guard` is on.
- **Context / question:** The article template gated two LaTeX files and only warned about a typed decimal, because its numbers came through verified macros.
  A book has no macros, and the owner chose that a number reaches a chapter through a code cell that prints the sentence, or through a citation.
  The owner also chose that CI checks notebooks by hashes rather than by executing them.
- **Alternatives rejected:**
  - Keeping the typed-decimal check as a warning: a typed result would pass with a line that readers learn to skip.
  - A waiver for any stated reason, such as `<!-- num: REASON -->`: it would cost nothing to bypass the gate.
    The only waiver names a key that must exist in `references.bib`.
  - Reading digits inside math: equations and the parameter values of a model belong there, so nearly every model paragraph would fail.
    The hole this leaves, a result typed as `$0.42$`, is named in the gate, in its README and in the pull request template.
  - Applying the three-sentence rule to every block: a list item, a hint, a callout or a source note is short by design.
  - Executing the notebooks in CI to compare outputs: execution needs the notebook environment and minutes per chapter.
    Plotly also writes random identifiers, so two executions never match byte for byte.
  - Keeping the source text for the overlap check in CI, as a secret or a stored asset: that places copyrighted text where the author has no control.
    It stays in the git-ignored `vault/`, and CI prints SKIP.
  - Landing the rule that makes a prose-only chapter edit low risk in this step, as the plan said: a prose edit makes its notebook stale.
    Re-execution then rewrites the chart bytes, so the rule first needs stage 03 to reuse saved outputs.
    On 2026-12-21 the owner moved it to its own issue after this one.
- **Rationale:** Each gate refuses something a reader would otherwise see.
  That is a sentence that breaks the style, a number nobody can trace, a citation without an entry, a stale notebook, or an uncredited adaptation.
  The allowlist is short and explicit, so a human can read it in a minute and extend it through a decision rather than a waiver.
- **Confidence:** Medium.
  If the rewrite of the sample chapters in steps 9 and 10 needs awkward phrasing to pass the numbers gate, the allowlist is too narrow.
  If a reviewer finds a typed result inside math, that hole needs its own gate.
- **Trail:** issue #11; `scripts/checks/qmd.py`, `style.py`, `prose_numbers.py`, `references.py`, `notebooks.py`, `source_notes.py`, `text_overlap.py`, `run_all.py`; `scripts/tests/test_prose_gates.py`, `test_prose_numbers.py`, `test_chapter_gates.py`, `test_checks_runner.py`.

## D-0007: A prose-only chapter edit keeps its saved outputs and counts as low risk

- **Date:** 2026-12-21
- **Status:** Accepted
- **Decision:** When only the prose of a chapter changed, stage 03 copies the saved outputs into the rebuilt notebook instead of executing it.
  The risk gate then marks the pair low when the code cells, every block Pandoc could read as metadata and the outputs are unchanged.
  No changed line may hold a digit.
  Every changed line must pass an allowlist of plain prose: letters, punctuation, emphasis, citations, cross-references, and math built from a fixed list of TeX commands.
  Rule F, in stage 04 and the notebook gate, requires every cell of a committed notebook to be what its source builds to.
- **Context / question:** The owner wants a prose fix to merge from a phone, and the plan placed that rule in step 5 (D-0006).
  A prose edit makes its notebook stale, and executing it again rewrites every chart, because Plotly draws random identifiers.
  The pull request then always shows changed outputs, so no rule could see that only prose moved.
- **Alternatives rejected:**
  - Always executing again and keeping every chapter edit high: each typo fix would need a desk review, which defeats the low class for the most common edit of a book.
  - Replacing the random Plotly identifiers with stable ones after execution: that fixes one library, while times, float formatting or an upstream change can move other outputs.
    Copying the outputs is exact for every library.
  - Classifying the notebook from its diff text: the lines of a notebook diff are JSON fragments, and a hunk cannot show whether a line sits in an output.
    The gate parses both versions of the file instead.
  - Letting the risk gate trust the markdown of the notebook without rule F: a sentence typed into the notebook would pass every gate.
    It would then reach the site unreviewed, because its record still matches the source.
  - Counting any line outside a code fence as prose: an inline `{python}` span executes, and HTML, a shortcode or a link target changes what a reader sees or loads.
    A security review of the first version of the rule found these, so such a line is high.
  - Listing the known kinds of active markup and refusing those: a second review found MathJax commands, heading attributes and YAML keys that the list missed.
    An allowlist sends whatever nobody thought of to a desk review, at the cost of some harmless lines, such as a block quote.
  - Allowing years and figure numbers on a low line: a phone is the wrong place to check any number, so any digit on a changed line makes the edit high.
- **Rationale:** The outputs of a code cell depend on its code and options, the data, the lock, the pipeline code and the token values, and never on the markdown around it.
  When all of those match, the saved outputs are the outputs, and executing again adds noise without evidence.
  The record keeps `executed_from`, the source the outputs came from, so the reuse stays visible.
- **Confidence:** Medium.
  A chapter whose code reads its own markdown, or a cell whose output depends on the time or the network, would break the premise of reuse.
  `--fresh` executes every chapter, and a reviewer who suspects either case should use it.
- **Trail:** issue #13; `code/03_execute.py` (`reuse`), `code/notebook.py` (`cell_key`, `differences`), `code/chapters.py` (`build`), `code/04_validate.py` (rule F), `scripts/checks/risk_gate.py` (`prose_only`); `scripts/tests/test_execute_validate.py`, `test_risk_gate.py`.

## D-0008: The public site is assembled into its own folder and copied to a sibling checkout that remembers what it wrote

- **Date:** 2026-12-21
- **Status:** Accepted
- **Decision:** Stage 06 writes the whole public site into `build/site/`, from `book.yml`, the pages in `src/`, the skeleton in `site/` and the executed notebooks.
  Quarto renders that folder with execution turned off, locally and in CI, with Quarto checked against a pinned digest.
  `code/tools/publish.py site` copies the folder into the local checkout of the public site repository and records the hash of every file it wrote.
  A file changed or deleted there by hand stops the next publish until the fix is ported back to the sources.
- **Context / question:** The authoring repository is private, and the readers see a separate public repository whose issues they use to report mistakes.
  Something must decide which files go public, render them without executing code, and move them across without losing a fix made on the public side.
- **Alternatives rejected:**
  - Rendering at the root of the authoring repository with a committed `_quarto.yml`: the render would see `src/`, `vault/` and the pipeline, and nothing would list what goes public.
    An assembled folder holds exactly the published files.
  - Letting Quarto execute the notebooks, with or without its freeze cache: that would bypass the Colab-pinned kernel and the freshness record of D-0005.
  - Publishing from CI with a token that can push to the public repository: a write credential would sit in the private CI.
    A merge would then publish without the owner asking.
  - Mirroring the folder with a deleting sync: it would erase a fix a maintainer made in public.
    It would also delete the files only the public repository holds, such as a `CNAME` or a workflow.
  - Detecting hand edits from the commit history of the public repository: authorship and messages change under a squash or a rebase, while a hash compares the content itself.
  - Installing Quarto with the `quarto-dev/quarto-actions` setup action: it installs whatever it downloads without checking a digest, which breaks the hash-lock rule the Python packages follow.
  - Embedding plotly.js in every chart: each chart would carry several megabytes.
    The site loads one copy from a CDN, held by a subresource-integrity hash equal to the copy in the notebook environment.
- **Rationale:** One folder defines the public site, so a reviewer can read the list of what goes out.
  Copying is separate from committing and pushing, and each of those steps asks the owner first.
  The record lives beside the files it describes, so a publish from any clone knows which files are its own.
- **Confidence:** Medium.
  The first real publish to the demo repositories has not happened yet.
  If `quarto publish gh-pages` writes into the checkout in a way the record mishandles, or the public repository needs a file the build also writes, this decision needs revisiting.
- **Trail:** issue #15; `code/06_assemble.py`, `code/run_all.py` (`stages`), `site/`, `src/index.qmd`, `src/disclosure.qmd`, `src/license.qmd`, `code/tools/publish.py`, the `build` job of `.github/workflows/build-book.yml`; `scripts/tests/test_assemble.py`, `test_publish.py`, `test_pipeline.py`.

## D-0009: The AI layer of the hub is read from the executed notebooks and served as plain files

- **Date:** 2026-12-22
- **Status:** Accepted
- **Decision:** `code/ai_layer.py` builds one Markdown file per chapter from its executed notebook, keeping the prose, the analysis code and the printed text, and dropping figures and support code.
  It also writes `llms.txt`, `llms-full.txt` and `ai/book.json`, with absolute addresses taken from `book.yml`.
  Stage 06 puts them in a Quarto website in `build/hub/`, which copies them as they are and renders only the home page and the For AI page.
- **Context / question:** The plan gives the hub an AI layer of plain files and a For AI page, and no MCP server.
  The files must tell an assistant what a reader sees, and the numbers of a chapter exist only in the outputs of its code (D-0006).
- **Alternatives rejected:**
  - Building the chapter files from `src/*.qmd`: the prose holds no number, so an assistant would read sentences with every result missing.
  - Converting the rendered HTML pages to Markdown: the result would depend on the HTML of one Quarto version and on a converter, and would carry layout noise.
  - An MCP server, as the macro102 hub has: it needs hosting and upkeep for every book, while plain files work with any assistant and any host.
  - A knowledge-pack zip: a zip archive records times, so the same inputs would not give the same bytes, and `llms-full.txt` already serves a one-file upload.
  - Letting Quarto render the Markdown files as pages: the hub would then serve HTML copies that differ from what the stage wrote.
  - Dropping math from section anchors, as the macro102 builder did: Pandoc keeps the source of the math, so those anchors would miss the rendered headings.
  - A stage of its own for the hub: it reads the same pages and notebooks as the site, and one stage keeps one place that writes public trees.
- **Rationale:** An assistant that reads the executed chapter quotes the same numbers as the page, so the book and its AI copy cannot disagree.
  Absolute addresses let the files work in a chat, a project upload or a tool, far from the website.
  A render test finds every section anchor of `book.json` in the rendered pages, so a broken link fails CI instead of reaching a reader.
- **Confidence:** Medium.
  The llms.txt format is a proposal, and assistants support it unevenly.
  If an assistant reads the files badly, or a Quarto upgrade changes how it writes heading ids, this decision needs revisiting.
- **Trail:** issue #17; `code/ai_layer.py`, `code/06_assemble.py` (`hub_tree`), `hub/`, `src/hub.qmd`, `src/for-ai.qmd`, `code/tools/publish.py` (`hub`), the `build` job of `.github/workflows/build-book.yml`; `scripts/tests/test_ai_layer.py`, `test_assemble.py`, `test_publish.py`.

## D-0010: The sample data are prepared files copied from the macro102 site, with their notes beside them

- **Date:** 2026-12-22
- **Status:** Accepted
- **Decision:** `data/ch01/` and `data/ch05/` hold, byte for byte, the files the two sample chapters read, copied from `quarcs-lab/macro102-site` at commit `a67bb82`.
  Each folder keeps the macro102 data notes as its README, with a provenance note, and a gate requires the notes to name every file.
  No pipeline stage builds or downloads data.
- **Context / question:** Steps 9 and 10 execute the two sample chapters, so their data must exist first.
  Step 4 left the data stage for this step, and the plan put the notes in `data/raw/README.md`, a folder this repository no longer has.
- **Alternatives rejected:**
  - A data stage that downloads every series from its original source: the build would depend on the network and would change whenever a source revised its numbers.
  - Copying the `build_data.py` scripts: they read raw caches that exist only in the macro102 repositories, so they could not run here.
  - Copying every file of the two macro102 folders: Chapter 5 never reads three of them, and a template should carry only what its sample uses.
  - The data store for these files: they take under two megabytes, far below the size where a release asset pays off.
  - One index in `data/raw/README.md`, as planned: notes beside the files travel with them into the site, where a Colab user finds them.
  - Rewriting the macro102 notes in new words: they record sources, validations and quirks that a rewrite could get wrong, so they are kept word for word.
- **Rationale:** A copy pinned to one commit can be checked with `cmp` and gives the same bytes on every machine.
  The notes travel with the data into the site, so a reader in Colab sees where each number comes from.
  The gate keeps a new file from arriving without its notes.
- **Confidence:** High.
  A book whose data must stay current, such as one that tracks the latest releases, would need a data stage.
  It would record that choice in a decision of its own.
- **Trail:** issue #19; `data/ch01/`, `data/ch05/`, `data/README.md`, `scripts/checks/data_notes.py`, `scripts/tests/test_data_notes.py`.

## D-0011: In a chapter, a number from the data is printed by code, and the solutions run in a collapsed box

- **Date:** 2026-12-22
- **Status:** Accepted
- **Decision:** Every number in the prose of a chapter falls under one of six rules, and the practice problems keep their solutions in one collapsed box at the end of the chapter, whose cells run on the data.
  The six rules are these.
  - P1: a number read from a data file, or computed from one, is printed by a code cell, a `#| kind: helper` cell that prints its sentences with `Markdown(f"...")`.
  - P2: a value the text assumes, such as a parameter, a scenario rate or a threshold an exercise sets, is written as math.
  - P3: arithmetic on assumed values may sit in math, beside its inputs, as in $3/(1 + \bar{a}) = 1$.
  - P4: a definitional constant of a source, such as an age limit or the size of a country group, is spelled out, or the count is dropped when the sentence does not need it.
  - P5: a value quoted from a textbook is a named constant in the cell that uses it, with a comment naming the source; a value from an outside source that a problem takes as a given is math, with its source linked in the same sentence.
  - P6: labels such as "Check 5" and "the rule of 70" are on the allowlist of the gate.
  A data result is never written out in words to pass the gate, and a passage with no code, such as the overview, names the check or figure that computes a number instead of quoting it.
- **Context / question:** The numbers gate of D-0006 refuses a digit typed in prose, and Chapter 1 of the original book typed 345 of them.
  Issue #21 asked that "a result is never typed, inside math or out", which leaves open what to do with the arithmetic of a worked example and with values quoted from a textbook.
  The original solutions sat in `<details>` blocks, which cannot hold a code cell, so their results were typed and their Python never ran.
- **Alternatives rejected:**
  - A waiver comment on every line with a number: each waiver needs a key in a bibliography, and a data result typed under a waiver goes stale when the data are revised.
  - Writing data results in words, such as "about twenty-five times": it passes the gate and defeats its purpose.
  - Keeping the solutions in `<details>` with typed results: they would drift from the data, and their code would stay unexecuted.
  - One collapsed box per problem: Colab collapses a section only under a heading, and a problem is a paragraph, so the box would hide the problems after it too.
  - Citing the textbook with `[@jones2024]` from a `references.bib` on every line that quotes it: the quotes come from the original chapter and cannot be rechecked against a copyrighted book here, and the site has no bibliography yet.
    A named constant keeps each quote visible and attributed, and a later bibliography can cite it.
  - The rule of the issue as written, no number inside math either: it would forbid $w^* = 10$ in the worked example of the model, which is the derivation itself.
    The refined rule types no data result anywhere and lets assumed values and their arithmetic sit in math.
- **Rationale:** A number printed by code changes when the data change, so the prose cannot drift from the files it describes.
  A helper cell that prints a claim also asserts the parts of the claim that carry no number, such as "Germany ended below the United States", so a revised file stops the run instead of printing a false sentence.
  That check found one overstatement in the original: "the sharpest declines in more than 50 years" holds only as far as data that start in 1960 reach, and the cell now says so.
  Math is where a reader expects assumed values, and the gate does not read it.
  That makes P2 and P3 a narrow exception with a clear test: is the value assumed, or is it measured?
  The Solutions box is a `### ` heading followed by a `.book-fold` callout, the pattern the Setup box already uses.
  The builder saves it collapsed in Colab, and Quarto collapses it on the website.
- **Confidence:** Medium.
  The rules emptied the numbers gate on Chapter 1 without a waiver, but Chapter 5 may hold a kind of number they do not cover.
  P5 depends on the textbook quotes of the original chapter being right, and they were not checked against the book.
  A reader who finds the end-of-chapter box harder to use than solutions beside each problem would be a reason to make each problem a heading.
- **Trail:** issue #21; commits `5aebb6a` (allowlist), `511f8b3`, `3788a1f`, `f9ff4a4`, `9a9236a` (P1 to P5 in the text), `2c0bc19` (the Solutions box) and `79362de`; `src/ch01-introduction-to-macroeconomics.qmd`, `scripts/checks/prose_numbers.py`, `code/notebook.py`.

## D-0012: A sample chapter adapted from another book names its source and links to the original for what the sample lacks

- **Date:** 2026-12-22
- **Status:** Accepted
- **Decision:** Chapter 1 keeps the text of Chapter 1 of *Data Science and Macroeconomic Models*, with a callout under the title that names that book, its author and its license, CC BY-NC 4.0.
  A reference to a chapter, an appendix or an app that the sample lacks names "the original book" and links to it there.
  One Colab badge replaces the mind map and the seven companion badges of the original.
  The data links of the chapter point to this repository through a new token, `{{< book data_page_url >}}`.
  The code reads each file through a `data(name)` helper, from disk first and from the raw URL otherwise.
  The one link into the data notes of the original book is pinned to its commit `a67bb82`.
- **Context / question:** The chapter was written for a book of 21 chapters with companions, and the Sample Book has two chapters and, so far, no companions.
- **Alternatives rejected:**
  - Deleting every reference to a part the sample lacks: explanations such as "Chapter 6 explains why" would lose their pointer, and the sample would no longer show how a real chapter reads.
  - Keeping the mind map and the seven badges: they open the companions of the original book, and steps 11 to 14 add the companions of this one.
  - Writing the GitHub address of the data folder into the chapter: a fork under another name would point at the wrong repository, while a token is filled from `book.yml`.
  - Linking the data notes of the original book on its `main` branch: the target could change, and a commit cannot.
- **Rationale:** The callout gives the license its required attribution, and a reader always knows which book a link leads to.
  The token and the helper let the same chapter run from a clone, in Colab and in a fork without an edit.
- **Confidence:** High.
  A link to the original book can break if that site moves.
  Nothing in this repository checks outside links, so a reader would be the first to notice.
- **Trail:** issue #21; commits `590bd8a` (the token) and `f576463` (the rebrand); `code/chapters.py`, `scripts/tests/test_notebook_build.py`, `src/ch01-introduction-to-macroeconomics.qmd`.

## D-0013: A false finding of the secret scanner is fixed at its cause and ignored by its exact fingerprint

- **Date:** 2026-12-22
- **Status:** Accepted
- **Decision:** When gitleaks reports a value that is not a secret, the code that wrote it changes so that no later commit repeats it, and the finding already in history is listed in `.gitleaksignore` by its fingerprint: commit, file, rule and line.
  The first such finding was the `tokens` key of the freshness record, which is now `values`, with a test that keeps every key of the record clear of the words gitleaks reads as a credential.
- **Context / question:** The gitleaks job of PR #22 failed on commit `e863fd2`, the first committed notebook.
  Its generic-api-key rule read the record entry `"tokens": "<64 hex digits>"` as a leaked key, although the hex is a SHA-256 of the public URLs in `book.yml`.
  The job scans every commit, and history on a pushed branch is never rewritten here, so the finding stays in history whatever the code does next.
- **Alternatives rejected:**
  - An allowlist in a `.gitleaks.toml` for a regular expression, or a rule turned off for `notebooks/`: it would keep matching new values forever, and a real key pasted into a notebook output could pass under it.
  - Only the ignore line, with the key left as it was: every executed notebook would add a new finding, and the file would grow with each commit.
  - Moving the commits to a new branch without `e863fd2`: it rewrites what was pushed in all but name, which this repository refuses.
- **Rationale:** A fingerprint silences one finding in one commit and nothing else, so the scanner keeps its full reach over every other value.
  The renamed key removes the cause, and the test stops it from coming back under another name.
  The comment above each ignore line says what the value is, so a reviewer can check the claim.
- **Confidence:** High.
  A later finding in a committed output, such as a hash printed by a chapter, would need the same two steps, and a cause that cannot be changed would need a decision of its own.
- **Trail:** PR #22; commit `45df481`; `code/freshness.py`, `scripts/tests/test_execute_validate.py`, `.gitleaksignore`, `.github/workflows/secrets.yml`.

## D-0014: A chapter may use a package that Colab ships, added to the notebook environment through its pin

- **Date:** 2026-12-22
- **Status:** Accepted
- **Decision:** Fig. 8 of Chapter 5 keeps the option `trendline="ols"` of plotly, so `statsmodels`, which plotly calls for those lines, joins `requirements-notebook.in`.
  `code/tools/nbenv.py pin` then locks it to the version of the recorded Colab image, statsmodels 0.15.0, with the packages it needs.
- **Context / question:** The chapter of the original book draws one least-squares line for each starting year with `trendline="ols"`, and its text explains that option.
  Executed in `.venv-nb`, the cell failed, because plotly imports statsmodels for that option and the environment did not hold it.
  Either the environment gains a package, or the figure computes its lines another way.
- **Alternatives rejected:**
  - Fitting the lines with `np.polyfit`, as Fig. 9 already does, and drawing each one as a trace of its own.
    The environment stays smaller, but the figure code grows by a loop, and the chapter no longer shows an option that a reader can reuse.
  - Installing statsmodels from the cell with `pip`: the notebook would then differ from the pinned environment.
    Its freshness record would no longer name the environment its outputs came from.
- **Rationale:** Colab ships statsmodels, so the notebook runs there as it is, and the pin keeps `.venv-nb` the same as Colab.
  The lock records the new packages with their hashes, and the freshness record of every notebook names the lock, so a reader can tell which environment produced the outputs.
  The cost was one new execution of Chapter 1, because its lock hash changed.
- **Confidence:** High for this figure.
  A package that Colab does not ship would need a decision of its own, because the notebook would then not run in Colab as it is.
- **Trail:** Issue #23; commit `f3f1ea1` (its body says that the Chapter 1 record changed in `executed_from`; only `lock` changed, as `a0fa6c6` records); `requirements-notebook.in`, `requirements-notebook.txt`, `env/colab.json`, `code/tools/nbenv.py`.

## D-0015: The quiz page embeds its bank, the merge gate runs every fact-check, and numpy joins the tooling

- **Date:** 2026-12-22
- **Status:** Accepted
- **Decision:** A chapter quiz is one static page that carries its whole bank, the exam key included, while the bank file and its fact-check stay in this private repository.
  The merge gate runs every fact-check on every pull request, so numpy, which the fact-checks use, joins the tooling environment at the version of the recorded Colab image, 2.4.6.
  The page offers a translation menu only for the languages that `book.yml` turns on, and with none on it never loads the script of Google.
- **Context / question:** The quizzes come from the write-quiz skill of macro102, where the engine checks answers in the browser and the skill ran the fact-checks by hand.
  Three questions followed from moving it into a template whose gates run in CI.
  Where may the exam key live, when the site is static?
  Who runs the fact-checks once a bank is edited in a pull request, and in which environment?
  Which languages does the menu of a page offer, when each book chooses its own?
- **Alternatives rejected:**
  - A server that checks the exam answers: the key would stay hidden, but the book is a static site on GitHub Pages.
    A server would have to be hosted and kept running.
  - A hashed key in the page: an item has four or five options, so a reader recovers the key by hashing each one.
    The feedback of Practice needs the full key anyway.
  - No exam on the public site: the reader would lose the countdown, the review and the certificate, which are the point of the page.
  - Fact-checks run only by the skill, as in macro102: a hand edit of a bank in a pull request could then change a number that nothing checks again.
  - Fact-checks rewritten with the module `math` alone: the scripts would drift from the reviewed originals of macro102, and the next book would meet the same limit.
  - Fact-checks run in the notebook environment `.venv-nb`, with a SKIP in CI: CI never builds that environment, so the gate would never run them where a merge is decided.
  - A fixed menu of English, Spanish and Japanese, as in macro102: it suits that book only, and it loads a script of a third party on every page.
- **Rationale:** The quiz is for self-assessment, so a reader who decodes the page cheats only themselves.
  What stays private, in the authoring repository of a book, is the bank file, its fact-check and the review record.
  This template is itself a public repository, so its two sample banks and their fact-checks are public.
  Their pages were public already on the macro102 site, and they carry the same banks.
  The gate runs both fact-checks in under a second.
  It fails a pull request that breaks a number, a model claim, or the link from a chapter to its quiz.
  numpy at the Colab version keeps one version of it in the two environments of the repository, and the lock records it with its hashes.
- **Confidence:** High for the gate and for numpy.
  Medium for the embedded key: a book that grades its readers with the quiz would need a server, and so a new decision.
- **Trail:** Issue #27; commits `ddc776c` (the verbatim import), `bae177f` (numpy), `f73cb6f` (the engine and its placeholders), `5bb0e65` (stage 05) and `0d0ca83` (the gate); `code/quiz.py`, `code/05_companions.py`, `scripts/checks/quizzes.py`, `requirements.in`, `companions/quizzes/README.md`.

## D-0016: A lecture deck is rendered by stage 05 from one committed source, and every number it shows must trace to its notebook

- **Date:** 2026-12-22
- **Status:** Accepted
- **Decision:** A lecture deck is one committed file, `companions/slides/chNN/slides.qmd`.
  Stage 05 renders it with Quarto into `build/companions/slides/chNN/`, with the shared files of `code/assets/slides/`, the live figures of its notebook and the newest mind map.
  Stage 06 puts it on the site.
  The merge gate refuses a deck that shows a number its executed notebook does not hold, speaker notes included, with the allowlist of the prose gate.
  Two kinds of line are not read: the lines of the Sources slide, and a line that names its source by author and year.
  A line that quotes the values of a figure ends with `<!-- num: figure figK -->`, and the gate checks it against the data of that one figure.
  A deck reaches the facts of its book only through `{{< book KEY >}}` tokens, which stage 05 fills.
- **Context / question:** The decks come from the write-slides skill of macro102.
  There each deck folder was committed whole in the site repository, 10 to 11 MB of it.
  It held the source, copies of the shared files, the plots, and the rendered `index.html` and `slides_files/`.
  There the numbers of a deck were spot-checked by the author.
  This template assembles its site from sources, and every number it publishes must trace to code.
  How should a deck be built, and what should the gate ask of its numbers?
- **Alternatives rejected:**
  - Commit the rendered deck, as macro102 does: 10 to 11 MB of generated files per deck, which can drift from the source and which no reviewer reads.
  - Render the decks in stage 06 or in the render of the site: stage 06 assembles and renders nothing.
    The book render would read `slides.qmd` as a page of the book.
  - No number rule for decks: the Chapter 5 deck gave the growth of the D.R. of the Congo as −1.8 percent, where the figure of the sample holds −1.747.
    That drift between a companion and its chapter is the failure the book exists to prevent.
  - A trace of every number in its context: the gate cannot read meaning, so it checks a floor and prints a listing (`--numbers`) for the reader.
  - Read the HTML of a figure for the trace: it holds every data point of the chart, so almost any number would pass.
  - Accept a number that any figure value rounds to: with one decimal, some value of some figure almost always rounds to it, so the declaration names one figure.
  - Add the book title and the chapter page to the tokens of `code/chapters.py`: that table is hashed into every freshness record.
    Both notebooks would run again for tokens a chapter does not use.
- **Rationale:** One source per deck keeps the review of a deck to the deck itself, and a second render of both decks wrote the same 259 files byte for byte.
  CI installs the pinned Quarto before stage 05 already, so the decks need no new step there.
  On the two sample decks the number rule found 14 numbers that the sample chapters do not hold.
  The review that followed found one wrong number that the floor passed, and two lines whose hover values passed only by coincidence.
  The figure declaration turns a hover value from a silent pass into a claim the gate checks.
  The two mind maps arrive with the decks, because the title slide of a deck is the mind map of its chapter; their display in the chapter comes later.
- **Confidence:** High for the render in stage 05 and for the tokens.
  Medium for the number rule: it is a floor, and a small number that the notebook prints for another reason still passes.
  The deck put the investment rate of Korea in the 1950s at 13 percent, where the sample prints 14, and the gate passed it.
  A trace that reads each number in its sentence would replace it.
- **Trail:** Issue #29; commits `1ef5d47` (stage 05 and 06), `33aa88e` (the token `slides_url`), `b6d04a6` (the gate), `f449dde` (the figure declaration), `683f56a` (the deck tokens), `410a864` (the decks adapted) and `bb5d0ad` (the gate in the runner); `code/slides.py`, `code/05_companions.py`, `scripts/checks/slides.py`, `scripts/checks/README.md`.

## D-0017: An app page is built and rendered by stage 05 from one committed configuration, and every number of its text must trace to its notebook or its chart

- **Date:** 2026-12-22
- **Status:** Accepted
- **Decision:** The Data Apps page and the Model Apps page of a chapter are each one committed configuration, `companions/apps/data_apps/chNN.json` or `companions/apps/model_apps/chNN.json`.
  Stage 05 builds each page from its configuration and the saved charts of the notebook, with `code/apps.py`.
  It renders the page with Quarto on its own, in the format of the site, into `build/companions/apps/`, and stage 06 puts it on the site.
  The merge gate refuses a configuration that stage 05 would refuse, and a chapter that links a page it lacks.
  It also refuses a number in a title, hint, `where` line or takeaway that neither the notebook nor the chart of the entry holds.
  It reads those numbers with the trace that the slides gate uses.
- **Context / question:** The pages come from the write-data-apps and write-model-apps skills of macro102.
  There two scripts wrote each page as a notebook into the site repository, where it was committed, and edited the badges and `_quarto.yml`.
  The publish script rendered the pages before the book, and the configurations lived in the folders of the skills.
  There the numbers of a page were checked by the agent that wrote it.
  This template assembles its site from sources, and every number it publishes must trace to code.
  How should a page be built, where does its configuration live, and what should the gate ask of its numbers?
- **Alternatives rejected:**
  - Commit the generated page notebooks, as macro102 does: the four pages of the sample hold 0.11 to 1.66 MB each of copied outputs.
    Those copies drift from their notebook, and no reviewer reads them.
  - Let the render of the book render the pages, listed under `project.render`: a Quarto book renders only its chapters.
    A probe showed that it skips any other page in silence.
  - Make the pages chapters or appendices of the book: they would enter the sidebar and the numbering, which macro102 keeps them out of.
  - Keep two builders and two gates, one for each kind: the two pages share the walk of the notebook, the frame, the render and the trace.
    So one module serves both.
  - Ask a number read off a chart to declare its figure, as a deck does: an entry describes the one chart it names, so the declaration would repeat the entry.
  - No number rule for the pages: a takeaway that names a rate the chart never draws would ship, the drift the book exists to prevent.
  - Read the math of an entry too: its equations hold the exponents and constants of the model, which no output prints.
- **Rationale:** One source per page keeps the review of a page to its words.
  Stage 05 builds every page on every run, so a page can never go stale after a notebook changes, which macro102 had to check separately.
  The render on its own takes 4 to 5 seconds a page with the pinned Quarto that CI installs already.
  On the four sample pages the gate read 14 numbers and found no problem, and each was then read beside its source.
  Two of them were held by an unrelated cell as well as by their chart, so the listing now names the chart of the entry first.
  A browser check of each page at 1280 and 390 pixels moved all 28 controls and found each chart change.
- **Confidence:** High for the build in stage 05 and the render on its own.
  Medium for the number rule: it is a floor, a small number that the notebook prints for another reason passes, and the math of an entry is not read.
  The numbers in the math of the sample pages were checked by hand against the cells that set them.
  A wrong number found in the math of a page, or one passed by coincidence, would argue for a trace that reads each number in its sentence.
- **Trail:** Issue #31; commits `4831c14` (the import), `43c38dc` (`code/apps.py`), `554c3c9` (stages 05 and 06) and `b54fa6c` (the tokens).
  Then `0eb3f00` (the shared trace), `0a34b52` (the gate), `b9c4ef1` (the house style) and `8ae5651` (the gate in the runner).
  Then `7a6ee33` (the badges) and `3e6669b` (the skill and the browser check).
  The code to read is `code/apps.py`, `code/05_companions.py`, `code/06_assemble.py`, `scripts/checks/apps.py` and `scripts/checks/number_trace.py`.
