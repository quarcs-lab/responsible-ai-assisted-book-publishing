# Verification checklist

Every layer runs unless `--no-verify` is given, and then only the gate and the minimal sanity check at the end run.
A deck has no code, so its render is a pure Pandoc render, and every check reads local files.
Paths are relative to the root of the book: `DECK=build/companions/slides/chNN`, `T=code/tools/deck_checks`, and `WORK=<scratch>/chNN_deck`.
`WORK` is a scratch folder per chapter, so that two runs never collide.
The checklist comes from the write-slides skill of macro102 at commit 1cc99e8, with the paths, the gate and Layer F of this book (issue #29).

## Layer 0: render

```bash
.venv/bin/python code/run_all.py
```

Stage 05 must write `$DECK/index.html` (more than 30 KB) and `$DECK/slides_files/`.
On a failure, apply `render-and-fix.md`, at most three attempts.
A stage that stops writes nothing, so the last good build stays in place while you fix the deck.

## Layer G: the slides gate

```bash
.venv/bin/python scripts/checks/slides.py
.venv/bin/python scripts/checks/slides.py --numbers chNN
```

The gate reports no problem: no code block (S1) and nothing that would stop stage 05 (S2).
It also finds no number its notebook lacks (S3), and no link without a deck (S4).
Then read the listing beside the deck.
It shows the cell that holds each number, and a small number that the notebook prints for another reason passes the gate.
So check in context every number of ten or more, every decimal, and every number held only by prose or code.

## Layer A: static smoke test

```bash
BASE="$PWD/$DECK" node $T/smoke-test.js
```

It checks:

- the files of the folder, `plots/manifest.json`, and no `slides.qmd` (the source stays out of the site);
- the structure of reveal.js;
- the title slide is the mind map, full-bleed, and the Recap slide reuses it, with no byline;
- the chalkboard and the menu, at least ten speaker notes, the zoom overlay and the live-plot loader;
- the MathJax delimiters, and no code block;
- at least one live figure, every `data-fig` with its `plots/<id>.js` and its script tag, and a `.source-line` on every live-figure slide;
- exactly three act dividers, a Sources slide, and between 15 and 90 slides;
- every local path exists, and no `{{…}}` marker or unfilled `{{< book >}}` token is left.

## Layer B: screenshots and overflow (mandatory)

```bash
node $T/deck-shots.cjs "$PWD/$DECK/index.html" "$WORK/shots"
```

It shows every slide at 1280×720 with all its fragments, saves `NN.png`, and reports page and console errors, live plots that did not draw, and content below the slide.
Exit 0 means none.
Then look at every screenshot, and check that:

- the plots read on the dark canvas: no white-on-white buttons, invisible boxes, faint bands, legends over the data, or cut titles;
- the takeaway cards cover nothing;
- the equations are aligned and the tables do not wrap badly.

Fix a figure problem in the restyle of `code/slides.py`, which serves every chapter, or in `slides.qmd`.
Then build and shoot again.
A fix in the restyle changes the plots of every deck, so shoot every deck again after one.

## Layer C: math renders (mandatory when the deck has math)

```bash
node $T/math-check.cjs "$PWD/$DECK/index.html"
```

It visits every slide and fails if raw LaTeX shows.
The static smoke test sees only that the math became MathJax spans, so this is the check that sees it render.
If Playwright or Chrome is missing (exit 3), mark the layer `[~]`, and check the math by eye before the deck is published.

## Layer D: interaction (live figures)

```bash
node $T/interact-check.cjs "$PWD/$DECK/index.html"
```

For every live figure it hovers one data point and checks that Plotly reports that point.
It applies another step of every slider and every menu button through Plotly's own method, checks that the figure changed, and restores it.
Exit 0 means every check passed.
Look also at the screenshots of active buttons (Layer B).
A button may work and still be unreadable on the dark canvas, which no check sees.

## Layer E: content

- Every figure shown, and every study cited, is on the Sources slide, and every study is real.
- The acts match the mind map, and every branch of the map has a slide or is reported as folded.
- The wording is our own; when the book follows a textbook, read the notes against it, because this template has no overlap check for decks.

## Layer F: the chapter

- The badge sits after the quiz badge, and `run_all.py` kept the saved outputs (the prose-only path).
- `pytest` and `scripts/checks/run_all.py` pass.
- After `quarto render build/site`, `build/site/_site/slides/chNN/index.html` exists and the badge of the chapter page links `<site>/slides/chNN/`.
  Run `run_all.py` once more, because the render appends to `build/site/.gitignore`.

## Report template

```text
VERIFICATION REPORT — chNN
==========================
Render (0)            [✓] index.html (<size>) + slides_files/
Gate (G)              [✓] 0 problems · <n> numbers, <k> read in context, <f> figure lines
Smoke test (A)        [✓] <k>/<k> checks
Screenshots (B)       [✓] <N> slides, 0 errors, 0 undrawn plots, 0 overflows; every screenshot reviewed
Math (C)              [✓] no raw LaTeX on <N> slides
Interaction (D)       [✓] <p> live plots, 0 with problems
Content (E)           [✓] sources complete · mind map covered · own wording
Chapter (F)           [✓] badge · prose-only rebuild · gates · _site/slides/chNN/
Slide inventory       <N> slides: <p> live figures · <q> predict cards · <r> policy · <s> misconceptions · Devil's advocate y/n
Overall: PASS | FAIL
```

`[~]` is a warning, and a run passes when nothing is `[✗]`.
A warning goes into the pull request with its reason.
A human then decides whether the deck may be published.

## `--no-verify` minimal sanity check

The gate passes, and `index.html` is larger than 30 KB.
The folders `slides_files/` and `figures/`, the mind map and every `plots/<id>.js` the deck draws exist.
The report then says that the browser layers did not run.
