---
name: write-slides
description: "Write and check the lecture deck of one chapter of the book: a Quarto reveal.js deck about ideas, interpretation and teaching, with no code, whose figures are the chapter's own live Plotly figures (sliders, buttons, hover), taken from the executed notebook and re-themed for a dark canvas. The deck has three acts, question then live figure then interpretation, predict-then-reveal on model figures, policy applications, misconceptions, a Devil's-advocate slide, full speaker notes and a Sources slide, and its title slide is the chapter mind map. It writes companions/slides/chNN/slides.qmd, renders it with stage 05, passes the slides gate (every number traced to the notebook), checks the deck in a browser (smoke test, screenshots, math, interaction), links it from the chapter with the slides_url token, and opens a pull request. Use when the user asks to write, rebuild or check the slides or lecture deck of a chapter, for example /write-slides 5, optionally with --force."
argument-hint: "<N> [--force] [--no-verify]"
---

# write-slides

This skill writes the lecture deck of one chapter, which a teacher presents in a browser and a reader opens from the chapter.
The deck teaches the ideas of the chapter and never its code, and every figure in it is the live figure of the executed notebook.
One deck serves both audiences of the book, so it explains every figure for the student and gives the teacher full speaker notes.

The craft lives in four references.
[rhetoric-of-decks.md](references/rhetoric-of-decks.md) states the laws of a deck, [slide-mapping.md](references/slide-mapping.md) maps a chapter onto slides, [derivation-heuristics.md](references/derivation-heuristics.md) fixes the brief, and [slide-archetypes.md](references/slide-archetypes.md) gives the layouts.
Read all four before the first slide.

## Fixed facts

- A deck is one file, `companions/slides/chNN/slides.qmd`, and nothing else is committed for it.
- Stage 05 (`code/05_companions.py`) renders it with Quarto in a scratch folder and writes `build/companions/slides/chNN/`.
  It adds the shared theme and partials of `code/assets/slides/`.
  It adds the live figures of `notebooks/<slug>.ipynb` as `plots/<id>.js`, and the newest mind map `companions/mindmaps/<slug>-v<K>.webp` as `figures/mindmap.webp`.
- Stage 06 puts the deck on the site at `slides/chNN/`, and the hub, `llms.txt` and `ai/book.json` name it.
- The deck may use `{{< book KEY >}}` tokens: those of its chapter, `title` (the book) and `chapter_url` (the chapter page).
  Stage 05 fills them, and refuses a token a deck does not have.
- The slides gate (`scripts/checks/slides.py`) blocks a merge on a code block (S1) and on anything that would stop stage 05 (S2).
  It also blocks a number the notebook does not hold (S3), and a chapter that links a deck it lacks (S4).
- `code/slides.py` is the module behind all of this: the notebook walk, the restyle of the plots, the files of a deck, its problems and its render.

## What this skill does not do

- It writes no code into a deck and shows no static or textbook figure, only the live figures and the mind map.
- It puts no byline on the title slide, which is the mind map alone.
- It never executes a notebook: the live figures are the saved outputs.
  If a figure must change, change the chapter first, then rebuild.
- It changes nothing in the chapter except the badge.
- It does not embed the deck in the chapter page: the badge opens it.
- It never merges, never publishes the site and never pushes to a sibling repository unless the user asked for it in the conversation.

## Workflow

### 0. Pre-flight

1. Read the issue and work on its branch, `issue-<N>-<slug>` (CLAUDE.md, section 7).
2. Parse `N`, a chapter of `book.yml`, and the flags `--force` and `--no-verify`; refuse any other flag.
3. Stop and say so when the chapter has no executed notebook `notebooks/<slug>.ipynb`.
4. Stop and ask when the chapter has no mind map `companions/mindmaps/<slug>-v<K>.webp`.
   The title slide and the Recap slide are the mind map, and this template has no mind-map skill yet.
5. If `companions/slides/chNN/slides.qmd` exists and `--force` was not given, ask whether to overwrite it or to stop.
   This is the only question of a run.

### 1. Read the chapter

- The source `src/<slug>.qmd`: the learning goals, the Model overview, the Goal, What to notice and Key numbers of every figure, and the concluding remarks.
- The printed outputs of the notebook, as [slide-mapping.md](references/slide-mapping.md) lists them under Numbers.
- The live figures: `.venv/bin/python code/slides.py list N` prints one row per plot.
  A row gives the id, the figure, the kind, the website flag and the source note.
- The textbook the book follows, if it has one: its questions, its method, its equations and its examples, in our own words.

### 2. Derive the deck

Apply [derivation-heuristics.md](references/derivation-heuristics.md) and [slide-mapping.md](references/slide-mapping.md).
The three act dividers are the three branches of the mind map.
Each curated figure gets a question (and a Predict card for a model figure), the live figure with its source line, and an interpretation.
Add the key equations, the comparative statics, one to three policy applications, one or two misconceptions, a Devil's advocate, the takeaways, the Recap, the Closing and the Sources slide.
Print the SCOPE note (one line per slide, then the figures left out and why), and continue without waiting.

### 3. Write the deck

1. Start from [templates/slides.qmd.tmpl](references/templates/slides.qmd.tmpl) and the archetypes, and save `companions/slides/chNN/slides.qmd`.
2. Write assertion titles and exactly three `#` act dividers.
   Put one live figure per slide with its `<script>` tag and `.source-line`, LaTeX math on the slides, and full `::: {.notes}` on nearly every slide.
3. Take every number from the notebook.
   A number read off a figure, such as a hover value, goes on a line that ends with `<!-- num: figure figK -->`.
4. Give the Sources slide the heading `## Sources {.sources}`.
   Its last line links the chapter: `[{{< book title >}}, Chapter N]({{< book chapter_url >}})`.
5. Write in our own words, with the notation of the chapter, and cite every policy study by author and year on the slide notes and the Sources slide.
6. Run the pacing pass of [slide-mapping.md](references/slide-mapping.md): one idea per slide.

### 4. Build

```bash
.venv/bin/python code/run_all.py
```

Stage 05 checks every deck before it renders any, and stops on a problem with its line.
When it stops, it writes nothing, so the last good build stays in place.
A render error goes to [render-and-fix.md](references/render-and-fix.md), at most three attempts.

### 5. Pass the gate and read the numbers

```bash
.venv/bin/python scripts/checks/slides.py
.venv/bin/python scripts/checks/slides.py --numbers chNN
```

The gate must report no problem.
The listing shows every number of the deck and the cell that holds it, and a number the notebook prints for another reason passes the gate.
So read the listing beside the deck, and check in context every number of ten or more, every decimal, and every number held only by prose or code.

### 6. Check the deck in a browser (skip with `--no-verify`)

Run the layers of [verification-checklist.md](references/verification-checklist.md) with the Node checks in `code/tools/deck_checks/`.
They need Node and Playwright, which never enter `.venv`; the README of that folder says how to get them.
Then look at every screenshot, because a check that passes cannot see an unreadable plot.

### 7. Link, check and open the pull request

1. Add the badge after the quiz badge (or the Colab badge) on the first line of `src/<slug>.qmd`:
   `[![Open Lecture Slides](https://img.shields.io/badge/Open-Lecture_Slides-8e44ad?logo=revealdotjs&logoColor=white)]({{< book slides_url >}})`
2. Run `.venv/bin/python code/run_all.py`; stage 03 takes the prose-only path and keeps the outputs.
3. Run the merge gate: `.venv/bin/python -m pytest` and `.venv/bin/python scripts/checks/run_all.py`.
4. Render the site with `quarto render build/site`, and check that `build/site/_site/slides/chNN/index.html` exists and that the badge of the chapter page links it.
   Run `.venv/bin/python code/run_all.py` once more afterwards, because the render appends to `build/site/.gitignore`.
5. Commit in reviewable steps, each with `Refs #<issue>`: the deck, then the badge with its rebuilt notebook.
6. Append a dated bullet to `LOG.md`.
7. Push the branch and open the pull request with `Closes #<issue>`, with the report below in its body.

### 8. The report

```text
Deck written: Chapter N, <chapter title>
   Slides: <s> (<p> live figures, <q> predict cards, <r> policy, <m> misconceptions, Devil's advocate y/n)
   Gate: 0 problems   |  numbers: <n>, read in context: <k>, figure lines: <f>
   Browser: smoke <a>/<a>, math on <s> slides, <p> plots interact, <s> screenshots, all looked at
   Pull request: <url>   (the deck goes live when a human merges it and the book is published)
```

## Reference files

- [references/rhetoric-of-decks.md](references/rhetoric-of-decks.md): the laws, the audience, the three acts, assertion titles, the Devil's advocate.
- [references/slide-mapping.md](references/slide-mapping.md): from chapter elements to slides, curating figures, numbers, wording, math, pacing.
- [references/derivation-heuristics.md](references/derivation-heuristics.md): the fixed brief, the mind map as skeleton, the authority of each source, the SCOPE note.
- [references/slide-archetypes.md](references/slide-archetypes.md): every layout in Quarto markdown.
- [references/quarto-revealjs-guide.md](references/quarto-revealjs-guide.md): the files, the render, the front matter, the keys, the PDF handout.
- [references/verification-checklist.md](references/verification-checklist.md): the layers of checks and the report.
- [references/render-and-fix.md](references/render-and-fix.md): the catalog of failures and their fixes.
- [references/templates/slides.qmd.tmpl](references/templates/slides.qmd.tmpl): the skeleton of a deck.
- `code/slides.py`, `code/assets/slides/`, `code/tools/deck_checks/` and `scripts/checks/slides.py`.

## Acceptance tests

- The two sample decks pass the slides gate with no problem.
- Chapter 1 renders 43 slides with 8 live plots, and Chapter 5 renders 58 slides with 11 live plots.
- On each, the smoke test passes 26 of 26 checks, and the math renders on every slide.
- Every live plot answers hover, sliders and menus, and the screenshots show no error, undrawn plot or overflow.
- A run changes no file outside the deck, the chapter source, its notebook, and `LOG.md`.

## Version

- 1.0 of this template, ported on 2026-12-22 from the write-slides skill of macro102 (commit 1cc99e8).
- The mind-map steps, the appendix deck builders and the textbook overlap check of macro102 were left out.
