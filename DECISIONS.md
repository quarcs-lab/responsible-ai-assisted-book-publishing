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
