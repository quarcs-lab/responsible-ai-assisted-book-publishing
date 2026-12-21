# CLAUDE.md — Operating Manual for AI-Assisted Work in This Repository

This file governs how any AI agent (and any human) works in this repository.
**Read it fully before touching anything.** It is loaded automatically by Claude
Code at the start of every session; other agents should be pointed at it first.

> **Prime directive.** AI has collapsed the cost of *doing* research work —
> coding, cleaning data, running analyses — but *not* the cost of *verifying*
> that the work is correct. The gap between the two is **verification debt**.
> Everything in this repo exists to keep verification *cheaper than the work*:
> leave a trail a human can check in small, bounded pieces. And remember —
> **a computer can never be held accountable. A named human signs every merge.**

This workflow operationalizes the practices in Paul Goldsmith-Pinkham,
*"Integration and Collaboration in AI Research Work"*
(https://paulgp.substack.com/p/integration-and-collaboration-in).
`docs/verification-debt.md` sets out the idea and the tiers in full.

---

## 1. Project overview & the research task

- **Goal:** a reproducible empirical study of the Solow growth model on the
  Penn World Table 11.0 (`data/raw/pwt110.dta`, real values in 2021 US$).
- **Question:** the model makes two predictions that empirical work usually
  tests apart. Does capital accumulation explain the *level* of income? Does
  initial income predict subsequent *growth*? We estimate both on one panel,
  with four estimators that differ only in the variation they keep, which
  separates differences *across* countries from changes *within* one.
- **Unit of observation:** a country and a non-overlapping five-year interval.
  Two blocks of equal length, 1959–1989 and 1989–2019, hold six intervals each.
- **Deliverable:** `manuscript.tex` (the article) + `appendix.tex` (the online
  appendix) → PDFs, where **every number, table, and figure is emitted by code**
  in `code/`. Nothing is typed by hand. `data/clean/` ships the committed
  replication package alongside.
- **The pipeline (memorize this):**

  ```
  data/raw/pwt110.dta            (immutable, committed, never edited)
        │  01_build.py       intervals, variables, sample masks
        ▼
  data/derived/panel.parquet  +  build_stats.json      (git-ignored)
        │  02_validate.py    hard gates A–D; non-zero exit on any FAIL
        │  03_analyze.py     every estimate; estimates.tex; fits.parquet
        │  04_figures.py     reads fig_annotations.json; computes nothing
        │  05_export_clean.py  data/clean/ + codebook assertion
        ▼
  tables/*.tex + tables/estimates.tex + figures/*.pdf + data/clean/
        │  \input{} / \includegraphics{} / inline_estimates.py
        ▼
  manuscript.tex + appendix.tex ──CI──► PDFs ──► submission/ ──► a journal
  ```

> **Reusing this template for your own project?** Rewrite this section to your
> question and data, replace the `code/` scripts and `data/raw/` file, and reset
> `DECISIONS.md` / `LOG.md`. Keep everything from §2 onward unchanged — those
> rules are project-agnostic, and `scripts/template/upgrade.py` replaces them,
> between the two `TEMPLATE-CORE` markers, when the template improves. A
> folder, rule or command that only this project has goes in this section,
> under a heading of its own, never in the sections below.

---

<!-- TEMPLATE-CORE:BEGIN. The template owns this file from here to the closing marker; edit above this line (issue #15). -->
## 2. The five golden rules

1. **Ask for the trail before the work.** Every task begins with a short plan
   that states *how the result will be verifiable* — which script runs, which
   output file it writes, and what a human should re-run to confirm it. No plan,
   no code.
2. **Ship reviewable commits, not code dumps.** One logical step per commit. A
   human reviews the *diff*, never the whole codebase. If a change cannot be
   read in a few minutes, split it.
3. **`DECISIONS.md` / `LOG.md` are a map, not a verdict.** They tell a human
   *where to look* and *what to re-run*. You may be wrong, or may have skipped a
   step. **Never record work as done that you did not actually run and observe.**
4. **Route all feedback through GitHub Issues.** Titled, permanent, indexed.
   Reference issues from commits and logs with `#N`. Resolve them on a branch
   via a Pull Request — never by silently editing `main`.
5. **No number in the draft is typed by hand.** Code emits `tables/*.tex` and
   `figures/*.pdf`; the manuscript `\input{}`s / `\includegraphics{}`s them; git
   connects the two. If a number in the PDF cannot be traced to a script output,
   it is a bug.

---

## 3. Repository map

This table lists what every project made from the template shares. A folder,
rule or command that only one project has goes in its section 1, under a
heading of its own, so that this section stays the same in every project.

| Path | Purpose |
|------|---------|
| `code/` | Analysis scripts, numbered in run order. `run_all.py` reproduces everything. |
| `code/tools/` | Author-run tools that are deliberately *outside* the pipeline: inlining numbers, and the data store. |
| `data/STORE.lock` | Digests of the large files kept out of git as GitHub Release assets. Changed only by `datastore.py push`, through a PR. |
| `data/raw/` | Immutable input, documented in `data/raw/README.md`. **Never edit or overwrite.** |
| `data/derived/` | Machine-built intermediates. Git-ignored; rebuilt by code. |
| `data/clean/` | The committed replication package + its codebook. Never hand-edit. |
| `tables/` | Code-emitted bare `tabular` files + `estimates.tex`. Committed. |
| `figures/` | Code-emitted `.pdf` figures. Committed. |
| `manuscript.tex` | The article. `\input{}` / `\includegraphics{}` for every exhibit. |
| `appendix.tex` | The online appendix, under the same rules. |
| `references.bib` | Bibliography. Every entry verified; see `docs/reference-verification.md`. |
| `scripts/checks/` | Prose gates: style, inlined numbers, references. **Blocks a merge.** |
| `scripts/tests/` | Pytest suites + a synthetic fixture world. **Blocks a merge.** |
| `scripts/audit/` | Independent re-derivation. Out of band. |
| `scripts/robustness/` | Out-of-band stress arms with a control arm. |
| `scripts/replication/` | The referee-facing runner over `data/clean/`. |
| `scripts/submission/` | Assembles `submission/` with an anti-drift manifest. |
| `scripts/template/` | Upgrades a project to a newer version of the template core (`upgrade.py check` / `apply` / `diff`). Owner-run; not a tier. |
| `scripts/cloud/` | Setup script for a Claude Code cloud environment (lane 2). Not a tier. |
| `scripts/mac/` | Keeps a Remote Control session alive on the work Mac (lane 3). Owner-run; not a tier. |
| `scripts/admin/` | Applies and checks the GitHub settings and the `main` ruleset, one approved step at a time, and holds the owner's merge helper `mergepr.zsh`. Owner-run; not a tier. |
| `docs/` | Writing guides, method notes, and report archetypes. |
| `AGENTS.md` | For agents of other vendors (Codex, Copilot): points to this file and holds their Code Review Rules. |
| `DECISIONS.md` | Methodological choices: rationale, alternatives, confidence, trail. |
| `LOG.md` | Plain-language dated narrative a coauthor can follow. |
| `.github/` | Issue form, PR template, and CI. |
| `.claude/` | The style skill, slash commands, and a permission deny-list. |
| `.template/` | `manifest.toml`: which files are the shared core and which the project owns. A project may add `local.toml` to keep shared files for itself. |

---

## 4. How to start any piece of work (plan first)

Before writing code, respond with three things and wait for confirmation on
anything non-trivial:

1. **What** you will do — one logical step.
2. **How it will be verified** — the exact script/output/check that proves it,
   and what a human should re-run to confirm (rule #1).
3. **Which files** you will touch.

Then implement *that step only*. Smaller chunks are more reliable and far easier
to verify than one big autonomous run.

---

## 5. Commit discipline

- **When:** commit when one logical step is complete and self-consistent — the
  script runs and its outputs regenerate. Commit *per step*, not "end of
  session."
- **One logical step per commit.** Never mix data-building, analysis, and prose
  in the same commit.
- **Regenerate outputs in the same commit as the code that produces them,** so
  `tables/` and `figures/` never drift from `code/`.
- **Message format:**

  ```
  <type>: <what changed> (<why, in a few words>)

  <body: what changed, why this way, and how you verified it —
   e.g. "re-ran run_all.py; one table regenerated, every other output unchanged">

  Refs #<issue>        (or "Closes #<issue>")
  ```

  Types: `data`, `analysis`, `table`, `figure`, `paper`, `docs`, `chore`, `fix`.
  The body **must** explain *why* and **state the verification you actually ran**.

- Never commit secrets, anything under `data/derived/`, or LaTeX build junk
  (see `.gitignore`).

---

## 6. `DECISIONS.md` vs `LOG.md` — what goes where

- **`DECISIONS.md` = *why the analysis is the way it is.*** Append an entry
  whenever you make a methodological choice that has a defensible alternative
  (sample, variable construction, estimator, controls, a cleaning rule). Record
  the rejected alternatives, the rationale, a **confidence level**, and links to
  the commit/issue/script. If a later decision supersedes an earlier one, add a
  new entry and mark the old one *Superseded* — never rewrite history.
- **`LOG.md` = *what happened, in order, in plain language.*** Append a dated
  bullet after each meaningful step so a coauthor can follow the story without
  reading code. Narrative, not justification.
- **Rule of thumb:** a *choice with alternatives* → `DECISIONS.md`; an *event* →
  `LOG.md`. Most substantive steps touch both. Both are a map to verify, never
  proof that the work is correct.

---

## 7. The issue-driven loop

All feedback, bugs, and validation/robustness requests become GitHub Issues.
For each issue:

1. **Read** the issue; restate its acceptance criteria and the trail it asks for.
2. `git switch -c issue-<N>-<slug>` — work on a branch.
3. Implement in reviewable commits, each referencing `Refs #<N>`.
4. Update `DECISIONS.md` / `LOG.md` as needed.
5. Push; open a PR that fills `.github/PULL_REQUEST_TEMPLATE.md` and says
   `Closes #<N>`.
6. A **human** reviews the diff and merges. The merge closes the issue and CI
   rebuilds the PDFs. The `risk-gate` check marks the PR **low** (docs, logs,
   prose without numbers: may merge from a phone once CI is green) or **high**
   (everything else: stays red until the owner reads it at a desk and adds the
   `desk-reviewed` label by hand). An agent never adds that label and never
   merges, and never calls the owner's merge helper `mergepr`
   (`scripts/admin/mergepr.zsh`). Preview a branch with
   `python3 scripts/checks/risk_gate.py classify`. See D-0019.

Use the `gh` CLI for all of this (`gh issue view`, `gh pr create`, `gh pr merge`).

---

## 8. No hand-typed numbers — wiring results into the paper

- **Tables:** code writes `tables/<name>.tex` as a **bare booktabs `tabular`** —
  no float, no caption, no notes. The manuscript owns the float, the caption
  (above a table, below a figure), and the justified `\tablenotes{}` paragraph.
  That split is not cosmetic: a caption inside a generated file could only be
  fixed by editing a generated file, which this repository forbids.
- **Figures:** code writes `figures/<name>.pdf`; the manuscript does
  `\includegraphics{}`. `code/04_figures.py` **computes nothing** — it reads
  `data/derived/fig_annotations.json`, written by the analysis stage, so a
  figure can never disagree with the table beside it.
- **In-text numbers:** `code/03_analyze.py` writes LaTeX macros into
  `tables/estimates.tex`, e.g. `\newcommand{\betaMain}{0.42}`.
  Draft prose may use `\betaMain` directly.
- **Inlined literals (the shipped form).** Before submission, run
  `python code/tools/inline_estimates.py`. It replaces each macro with its
  literal value and appends a provenance comment naming the macros the line
  consumed:

  ```latex
  ... a slope of 0.42 in the full sample against 0.17 after 2000.  % src: betaMain=0.42, betaLate=0.17
  ```

  The prose then reads as plain sentences, which makes hand-revision cheap.
  `scripts/checks/inlined_numbers.py` fails if the prose and `estimates.tex`
  ever disagree, in either direction. **Change a number only by re-running
  `code/run_all.py` and then `inline_estimates.py`.** Typing one yourself is
  exactly what the gate catches, which is the point.
- **Method before plumbing.** Verify the *analysis* is right before wiring its
  results into the draft. Clean provenance can faithfully publish a wrong
  estimate.
- **Cited constants vs computed numbers.** A constant quoted from the
  literature or from a data provider (a dataset version, a sensor resolution)
  may be typed *with its citation*. Anything computed by this repository is a
  macro or an `\input{}` — no exceptions. Pending results render as
  `\textbf{[PENDING]}` so a placeholder can never be mistaken for a value.

---

## 9. The three verification tiers

Read `docs/verification-debt.md` before changing any of this.

| Tier | What it is | Blocks a merge? |
|---|---|---|
| **The pipeline** | `code/run_all.py`, including the hard gates in `02_validate.py`. | Yes, by failing. |
| **The merge gate** | `pytest` and `python scripts/checks/run_all.py`. | **Yes. Both must be green.** |
| **Out of band** | `scripts/audit/`, `scripts/robustness/`, `scripts/replication/`, `scripts/submission/`. | No. Run deliberately; record the outcome in `LOG.md`. |

The out-of-band tiers **audit the pipeline; they are not the pipeline.** Each
writes only into a git-ignored tree and asserts that the committed outputs are
unchanged before and after it runs.

### The human verification checklist (run before merging)

A **human** runs this — the agent cannot self-certify.

- [ ] `python code/run_all.py` reproduces every `tables/*.tex`,
      `figures/*.pdf` and `data/clean/` file from `data/raw/` with no manual
      steps.
- [ ] The `reproduce` check is green: on the reference system (Linux in CI),
      two runs in a row leave every output byte-identical to the commit.
      Byte-stability is engineered (`Agg` backend, no PDF timestamp, locked
      font library, fixed CSV digits, math pinned against CPU differences),
      not hoped for (D-0025).
- [ ] On a Mac, `python scripts/checks/compare_outputs.py` reports every output
      within tolerance. Expect `git status` to show a data file after a local
      rerun when another math library moves its last digits; restore it.
- [ ] `pytest` is green and `python scripts/checks/run_all.py` reports zero
      hard violations.
- [ ] Spot-check 2–3 numbers in the compiled PDF — each traces to a
      `% src:` comment and from there to `tables/estimates.tex`.
- [ ] **Read the rendered PDF, not just the log.** A float taller than the page
      is silently clipped and LaTeX issues no warning.
- [ ] The commits match what `DECISIONS.md` / `LOG.md` claim was done.
- [ ] CI is green and the PDF artifacts open.

---

## 10. Security & data rules

- Never commit credentials, tokens, or `.env` files; never print secrets to a
  log. See `.gitignore`.
- `data/raw/` is read-only truth; **never edit a file in it**.
- `data/derived/` is rebuildable → git-ignored. Do not commit it.
- `data/clean/` **is** committed, because it is the replication package. It is
  written by code and asserted against `build_stats.json`. Never hand-edit it.
- Keep large or private raw data *out* of git and document how to fetch it
  (`data/raw/README.md`). This repository commits its raw file only because it
  is small and public, which makes the template clone-and-run.
- A large file that may be shared goes to the data store (D-0027):
  `code/tools/datastore.py push` uploads it to a GitHub Release and records its
  digest in `data/STORE.lock`, which a PR reviews; `pull` fetches it and checks
  every digest before the file lands. An agent may run `status`, `verify` and
  `pull`; `push` always asks, and deleting a release or an asset is denied.
- **Every commit passes the versioned pre-commit hook** (`.githooks/pre-commit`,
  activated by the SessionStart hook). It refuses a file over 50 MB, a file whose
  name says it holds a credential, a nested repository, and new raw data unless
  the commit is run as `ALLOW_RAW_DATA=1 git commit ...` after documenting the
  file in `data/raw/README.md`. Fix what it reports; never skip it. A
  `PreToolUse` guard (`.claude/hooks/guard.py`) refuses `--no-verify`, changes to
  `core.hooksPath`, `gh auth token`, any shell command touching the
  `desk-reviewed` label, and a call to `mergepr`, which adds that label.
  CI repeats the checks and scans history with gitleaks.
  The design is in `.claude/commands/README.md`.

---

## 11. Environment / how to run

- Python: the version in `.python-version` (3.14), the only interpreter that has
  produced the committed outputs. CI reads the same file (D-0018).
- Dependencies: `requirements.in` lists the direct ones by hand;
  `requirements.txt` is the generated lock that pins every package with its
  SHA-256 hashes, and every install reads it with `--require-hashes`. After
  editing `requirements.in`, regenerate the lock with
  `uv pip compile requirements.in --universal --generate-hashes --python-version 3.14 -o requirements.txt`
  and commit both files. A version bump is a methodological event with its own
  issue, never a chore (D-0018).
- Set up: nothing to type. The SessionStart hook in
  `.claude/hooks/session-start.sh` builds `.venv/` from the pinned
  `requirements.txt` when it is missing, and writes the test fixtures, so a
  session on the web, on a phone by Remote Control, or in a fresh clone starts
  ready. It leaves a `.venv/` you built yourself alone. By hand, the same step is
  `uv venv && uv pip install --require-hashes -r requirements.txt`
  (or `python3 -m venv .venv && .venv/bin/pip install --require-hashes -r requirements.txt`).
- **Agents call the interpreter as `.venv/bin/python`** (for example
  `.venv/bin/python code/run_all.py`). That is the form the permission file
  allows without a prompt; a bare `python` is not guaranteed to be the pinned one.
- Reproduce everything: `python code/run_all.py`
  - `--strict` makes any skipped stage a failure (CI mode).
  - A stage whose inputs, code and environment are unchanged since its last
    successful run, and whose outputs are untouched, is reported "up to date"
    and not rerun (`code/cache.py`). `--force` reruns everything; CI always
    uses it, so no evidence ever rests on the cache (D-0026).
  - `--fixtures` runs the whole pipeline on synthetic data, writing only under
    `data/derived/_fixture_run/`. The committed outputs are never touched.
- Reference environment: Linux. The committed `tables/`, `figures/` and
  `data/clean/` are exactly what `.github/workflows/reproduce.yml` produces on
  its pinned Ubuntu runner; when an output changes, commit what that job keeps
  as its `reproduce-outputs` artifact. Elsewhere, check a rebuild with
  `python scripts/checks/compare_outputs.py`, which never touches the working
  tree (D-0025).
- Run the tests: `pytest`
- Check the prose: `python scripts/checks/run_all.py`
  (`--submission` additionally enforces the ceilings in `config.JOURNAL`, all of
  which ship as `None`, so each gate reports `SKIP` until you choose a journal.)
- Compile the paper: `latexmk -pdf manuscript.tex appendix.tex`
- Never hand-edit anything under `data/derived/`, `data/clean/`, `tables/`, or
  `figures/` — those are generated.

---

## 12. Never do

- **NEVER** type a computed number into `manuscript.tex` or `appendix.tex` by
  hand. The shipped files hold literal values, but they are written by
  `code/tools/inline_estimates.py` and gated by
  `scripts/checks/inlined_numbers.py` — typing one yourself trips that gate.
- **NEVER** claim you ran or verified something you did not actually execute.
- **NEVER** invent, fabricate, hand-fill, or "impute for convenience" a data value.
- **NEVER** write a DOI you did not resolve, or an access date that was not
  recorded. See `docs/reference-verification.md`.
- **NEVER** edit files under `data/raw/`.
- **NEVER** force-push or rewrite shared history (`main` or any pushed branch).
- **NEVER** resolve feedback by editing `main` directly — use an issue + a PR.
- **NEVER** commit secrets or anything under `data/derived/`.

The last four are also enforced mechanically by the deny-list in
`.claude/settings.json`, so an agent is refused rather than merely instructed.

The same file lets the routine loop run with no terminal at hand: file edits,
the pipeline, the gates, and branch, commit, push to an `issue-*` or `claude/*`
branch, and `gh pr create` run without a prompt. A push to `main` is denied and
`gh pr merge` always asks, so a named human still signs every merge.
<!-- TEMPLATE-CORE:END -->
