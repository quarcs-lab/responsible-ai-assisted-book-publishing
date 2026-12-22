# `scripts/checks/` — the chapter gates

These are the automated guards on everything the book says and on the notebooks that say it.
They read the chapter sources under `src/`, `references.bib` and the committed notebooks under `notebooks/`.
They also read the companions: the quiz banks under `companions/quizzes/`, the lecture decks under `companions/slides/` and the app pages under `companions/apps/`.
They block a merge when a hard rule is broken.
CI runs them on every push without executing a notebook, and a human still reads the prose afterwards.

```bash
python scripts/checks/run_all.py             # exit 1 on any hard violation
python scripts/checks/run_all.py --publish   # additionally fail on a [PENDING] or [FILL] marker
```

| Gate | What it refuses |
|------|-----------------|
| `style.py` | Prose that breaks a hard rule of the house style. |
| `prose_numbers.py` | A number typed into prose by hand. |
| `references.py` | A citation without an entry, or an entry a reader cannot resolve. |
| `notebooks.py` | A chapter whose notebook is missing, failed, leaks a home folder or is stale. |
| `source_notes.py` | A figure without a note that credits the source textbook (copyright guard). |
| `text_overlap.py` | A long run of words copied from the source textbook (copyright guard). |
| `data_notes.py` | A chapter data folder without a README, or a data file its README does not name. |
| `quizzes.py` | A quiz bank that breaks the schema or names the wrong chapter, a fact-check that fails, or a quiz link without a bank. |
| `slides.py` | A lecture deck that would not build, holds code, or shows a number its notebook does not hold, or a slides link without a deck. |
| `apps.py` | An app page that would not build or shows a number its notebook and its chart do not hold, or an apps link without its page. |

A gate with nothing to read prints `SKIP`, never a clean result.
Before the first chapter exists, every gate skips, and the bibliography gate skips until `references.bib` exists.
The two guard gates skip unless `companion_guard.enabled` is true in `book.yml`.
An unconfigured gate must never look like a satisfied one.

`qmd.py` is not a gate, but the reader that every prose gate shares.
It drops what is not prose: front matter, code, math, comments, HTML, tables, images and rows of badges.
It keeps a bold run-in head apart from the sentence that follows it, and it tells a citation such as `[@solow1956]` from a cross-reference such as `@fig-growth`.

`number_trace.py` is not a gate either, but the trace that the slides gate and the apps gate share.
It reads a line as `prose_numbers.py` does, and finds where an executed notebook holds each number the line shows.
That place is a printed output, the text of a figure, the prose of a cell or its code.
It also reads every number of a figure, its data included, so that a value read off a chart can be checked as the reader sees it on hover.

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
| W1 | A line runs longer than thirty words. |
| W3 | A `[PENDING]` placeholder survives. |

A book is made of short pieces, so H5 does not apply to every block.
A list, a callout, a hint or a solution in `<details>`, and a quotation are exempt.
So are a source note, a "Your turn" prompt and a practice problem.
A lead-in is exempt too, when it ends with a colon or runs into a code cell, a list, a table, an image or a callout.
Display math does not end a paragraph, so an equation does not split the argument around it.
Anything else that is genuinely short says so on the line before it, with a reason:

```markdown
<!-- style: allow-short-paragraph the chapter ends on one sentence by design -->
```

A waiver with no reason is itself a hard violation.
An escape hatch that costs nothing to use soon stops meaning anything.
The reason also tells the next reader why the paragraph was left short.

## `prose_numbers.py` — no number typed by hand

A computed number belongs in a code cell that prints the sentence around it.
The saved output of the notebook is then the only place the number is written, and the notebook gate proves that it is current.

| Code | Rule |
|------|------|
| N1 | A digit is typed in prose, outside the allowlist. |
| N2 | A number is set alone in a code span, such as `` `0.42` ``. |
| N3 | A `<!-- num: cited KEY -->` waiver names a key that is not in `references.bib`. |

The allowlist holds what is never a result:

- years and decades;
- references such as Chapter 5, Fig. 3 or Appendix C.5, and an equation number such as (1);
- a name with a digit, such as G7 or COVID-19;
- the number of a list item or of a run-in head, and a century.

Math, code, link addresses and citations are not read.
A constant quoted from a source may be typed on a line that cites the source, with `[@key]` or `@key`, or that ends with `<!-- num: cited KEY -->`.
The bibliography gate checks every cited key, and N3 checks the key of a waiver.

Math is not read, because the equations and the parameter values of a model belong there.
That leaves one hole: a result typed as `$0.42$` passes this gate.
A reviewer therefore reads any math that holds a decimal, and the pull request template asks for that check.

## `references.py` — the bibliography

A bibliography is where an AI-assisted draft fails quietly.
A citation that renders can still name an entry that does not exist, and an entry that renders correctly can still carry an identifier nobody can resolve.
This check reads `references.bib` directly rather than trusting a rendered page.

| Code | Rule |
|------|------|
| R1 | A required field is missing for the entry type. |
| R2 | A DOI is dressed with a scheme or a `doi.org` prefix, or does not parse. |
| R3 | A key is cited in a chapter but not defined in the bibliography. |
| R4 | The same key is defined twice. |
| W1 | An entry is defined but never cited. |
| W2 | A key does not follow the `firstauthorYYYY` convention. |
| W3 | An entry ends with a comma before its closing brace. |

The chapters cite in Pandoc syntax, and `nocite: "@*"` in the front matter of a chapter counts every entry as cited.
An R is something a reader cannot resolve, so it blocks a merge.
A W is a house convention, so it informs a human instead of stopping the work.
Resolving the identifier remains the human step, because a correct render proves nothing about the entry that produced it.

## `notebooks.py` — the committed notebooks

It applies the rules of stage 04 (`code/04_validate.py`) to the committed notebooks, without a kernel.

| Code | Rule |
|------|------|
| A | Every chapter of `book.yml` has a valid `notebooks/<slug>.ipynb`. |
| B | Every code cell ran, in order, and no output is an error. |
| C | No output prints a home folder, such as `/Users/<name>` or `/home/<name>`. |
| D | The freshness record matches the source, the token values, the data, the notebook lock and the pipeline code. |
| E | No notebook in `notebooks/` is missing from the table of contents. |
| F | Every cell is what the source builds to, outputs aside. |

Rule C looks for any home folder, because CI runs on a machine other than the one that executed the notebook.
A stale notebook is fixed by running `python code/run_all.py` where the notebook kernel exists and committing what it changes, never by editing a notebook or its record.
The notebook and its record then change in the same commit as the inputs that made them stale.

## `source_notes.py`, `text_overlap.py` — the copyright guard

A book that follows a copyrighted textbook turns on `companion_guard` in `book.yml`.
`source_notes.py` then requires every figure in a notebook to be followed by a note that starts `**Source`, names the textbook and links to it (S1 to S3).
`text_overlap.py` lists every run of ten or more words that a chapter shares verbatim with the text of its source chapter (T1); `--min N` changes the length.

The source text lives in `vault/<slug>.txt`, `.md` or `.tex`, in the git-ignored `vault/` folder, because it is the copyrighted work of another author.
CI never holds it, so the overlap gate prints `SKIP` there and protects the book only on a machine that does.
A quotation in quotation marks or in a block quote is not compared, because quoting with a citation is how a book uses the exact words of another author.

## `data_notes.py` — the notes of the data

A chapter reads its data from `data/<nn>/`, and stage 06 copies that folder into the public site.
The gate requires a `README.md` in each such folder (D1) and requires the README to name every other file of the folder by its path (D2).
It checks that the notes exist, never that they are right, so a reviewer still reads them beside the data.

## `quizzes.py` — the quizzes

A chapter quiz is a bank, `companions/quizzes/banks/chNN.json`, and a fact-check, `companions/quizzes/checks/chNN_factcheck.py`, that recomputes every number and model claim in it.
Stage 05 builds the quiz page from the bank, and this gate makes sure that no bank merges unless it would build and its numbers still hold.
It is the only gate that runs code from the book, and it runs each fact-check in the tooling interpreter, isolated with `-I`.

| Code | Rule |
|------|------|
| Q1 | The bank loads and passes the validator of `code/quiz.py`: the schema, its chapter in `book.yml`, and the titles it names. |
| Q2 | The bank has its fact-check. |
| Q3 | The fact-check exits 0. |
| Q4 | A chapter that links its quiz through `{{< book quiz_url >}}` has a bank. |
| Q5 | A fact-check has its bank. |

The validator also reports cues that let a test-wise reader score without the concept, such as a key that is always the longest option.
Those print as `WARN` and never fail, because each one needs a reader to decide whether it is a real cue.
A book with no bank and no quiz link prints `SKIP`.

## `slides.py` — the lecture decks

A lecture deck is `companions/slides/chNN/slides.qmd`, and stage 05 renders it with Quarto, the live figures of its notebook and the mind map of its chapter.
This gate makes sure that no deck merges unless it would build and every number it shows can be found in its executed notebook.
It reads a deck as `prose_numbers.py` reads prose, speaker notes included, with the same allowlist.

| Code | Rule |
|------|------|
| S1 | The deck holds no code block, because its figures are the live figures of its notebook. |
| S2 | The deck has no problem that would stop stage 05: its chapter, its notebook, the plots it draws and the mind map it shows. |
| S3 | Every number in the deck appears in its executed notebook: in a cell, a printed output or the text of a figure. |
| S4 | A chapter that links its deck through `{{< book slides_url >}}` has one. |

Two kinds of line are not read for S3: the lines of the Sources slide, and a line that names its source by author and year.
A line that ends with `<!-- num: figure fig9 -->` quotes values of that figure, which the gate checks against its data, rounded as the deck writes them.
S3 is a floor rather than a fact-check, because a small number that the notebook prints for another reason passes.
For that reason `python scripts/checks/slides.py --numbers ch05` lists every number of a deck with the place that holds it, so a reviewer can read each one in context.
A book with no deck and no slides link prints `SKIP`.

## `apps.py` — the app pages

The app pages of a chapter are its Data Apps page and its Model Apps page, and each is a configuration under `companions/apps/data_apps/` or `companions/apps/model_apps/`.
A configuration names charts of the executed notebook and gives each a title and a hint, and on a model page its equations, a "where" line and a takeaway.
Stage 05 builds the page from them and renders it with Quarto, so this gate checks what the page would say before it is built.

| Code | Rule |
|------|------|
| A1 | The configuration has no problem that would stop stage 05: its chapter, its fields, its notebook, and one chart for each entry. |
| A2 | Every number in the title, hint, "where" line and takeaway appears in the executed notebook, or is a value of the chart the entry names. |
| A3 | A chapter that links an app page through `{{< book data_apps_url >}}` or `{{< book model_apps_url >}}` has its configuration. |

A2 reads an entry as the slides gate reads a deck, so math is not read, and neither is a line that cites an author and year.
An entry describes the one chart it names, so a value read off that chart, rounded as the entry writes it, needs no declaration.
A2 is a floor like S3, and `python scripts/checks/apps.py --numbers ch05` lists every number of the pages of a chapter with the places that hold it, its own chart first.
A book with no configuration and no apps link prints `SKIP`.

## `risk_gate.py`, `repo_hygiene.py` — the repository guards

These two read no prose.
`risk_gate.py` classifies a pull request as low or high risk, and holds a high one until the owner adds the `desk-reviewed` label.
A chapter edit counts as low only when it changes prose alone: no code cell, no front matter, no digit, and a notebook whose code cells and outputs are untouched.
`repo_hygiene.py` refuses huge files, key files, nested repositories and unannounced raw data.
Both run in their own workflows, and their docstrings state every rule.
