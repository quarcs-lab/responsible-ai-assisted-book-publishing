<!-- Ported from the write-slides skill of macro102 at commit 1cc99e8. The craft is unchanged;
     the paths, tools and textbook are this book's (issue #29). -->

# Render-and-fix catalog

Failure modes for `write-slides` (Quarto revealjs), each with symptom → cause → fix. Apply the
**render-and-fix loop** (max 3 attempts) on a `quarto render` failure. Grows over time — append
new modes with the symptom quoted from the error.

---

## 1. Chalkboard incompatible with self-contained output  (the headline gotcha)

**Symptom.** `quarto render` errors: `Reveal plugin 'RevealChalkboard is not compatible with
self-contained output`.

**Cause.** `embed-resources: true` (self-contained single file) cannot bundle the chalkboard
plugin's assets.

**Fix.** Do **not** use `embed-resources: true`. The deck ships `index.html` + `slides_files/`
(the default). The template already omits `embed-resources`. Only enable it if a deck drops
chalkboard.

---

## 2. SCSS theme compile error

**Symptom.** `quarto render` fails in Dart Sass (e.g. "Undefined variable `$primary`", or a
bad `lighten()` argument).

**Cause.** A `site-brand.scss` rule references a variable Quarto hasn't defined yet, or a typo.

**Fix.** Keep variable *overrides* in `/*-- scss:defaults --*/` and *rules* in
`/*-- scss:rules --*/`. Use the brand tokens defined at the top of `site-brand.scss`
(`$question-blue`/`$method-purple`/`$result-green`/`$bias-red`/`$caution-orange`/`$causal-blue`/
`$method-violet`/`$evidence-green`/`$canvas`), not Quarto-internal names. Re-render.

---

## 3. Title slide shows no mind map / partial error

**Symptom.** The title slide is blank or shows a text title, or the render errors on the partial.

**Cause.** `visual-summary:` missing in the front matter, `figures/mindmap.webp` not copied into
the deck, or `title-slide.html` edited.

**Fix.** Stage 05 copies the newest `companions/mindmaps/<slug>-v<K>.webp` to
`figures/mindmap.webp` whenever the deck names that path; the slides gate (S2) reports a deck that
names it while the chapter has no mind map. Keep `visual-summary: "figures/mindmap.webp"`; keep
`code/assets/slides/title-slide.html` as it is. The Recap slide's `background-image` must be the
same path.

---

## 4. A live figure is blank, or shows "Missing plot figK"

**Symptom.** A figure slide shows an empty box, or the text "Missing plot …".

**Cause and fix.**
- *"Missing plot figK"*: `plots/figK.js` does not exist, or its `<script src="plots/figK.js">` tag
  is not on that slide. List the plot ids with `.venv/bin/python code/slides.py list N`; the
  slides gate (S2) names a plot the notebook does not hold.
- *Empty box, no error*: the loader's start hook ran after reveal's `ready` event. `live-plot.html`
  checks `Reveal.isReady()` first; keep the template verbatim.
- *Plot drawn at the wrong size*: `auto-stretch: false` must stay in the front matter, and the div
  sizes itself (`.live-plot`, `.short`, `.tall`).

---

## 5. An equation renders as a MathJax error

**Symptom.** An equation shows a "Math Processing Error" / red text; the static smoke test passed.

**Cause.** A macro MathJax can't process (rare — MathJax's macro set is broad), or a typo.

**Fix.** Correct the macro/typo (`\hat`/`\sum`/`\bar`/`\|…\|`/`\pm`/`R^2` are all fine). Always
eyeball math in a **real browser**, not just the static smoke test (see §7).

---

## 6. Slide overflows / figure too big

**Symptom.** Content spills past the slide.

**Cause.** A figure with `auto-stretch` disabled, or a slide overloaded with content.

**Fix.** Keep `auto-stretch: true` (default) and `fig-align: center` — Quarto bounds the image to
the slide. For text, apply the MB/MC pass (`rhetoric-of-decks.md`): one idea per slide; push
overflow to `::: {.notes}`. The theme caps images at `max-width:100%`.

---

## 7. Math shows as raw LaTeX (`\hat\alpha`) instead of typeset

**Symptom.** Slides display the LaTeX **source** — `\hat\beta \pm 2\,\mathrm{SE}` — not the typeset
math. The static smoke test passed (it only checks that `$…$` became `<span class="math">` spans,
NOT that they actually *render*).

**Cause.** `html-math-method: katex` is **broken in Quarto revealjs**: it emits
`<span class="math inline">\hat\beta</span>` (raw) and loads KaTeX, but adds **no auto-render
call**, so KaTeX is never invoked.

**Fix.** Use the **default MathJax** — do NOT set `html-math-method`. MathJax (the reveal math
plugin) renders `\(…\)` across the whole slide DOM (body, captions, headings, table cells).
**Verify in a real browser** — the static smoke test cannot see unrendered math. See the Playwright
math-render check in `verification-checklist.md` + `templates/math-check.cjs`.

---

## 8. The deck is built by stage 05, never committed

**Symptom.** The deck is missing from the site, or is unstyled.

**Cause.** In this book only `companions/slides/chNN/slides.qmd` is committed. Stage 05 renders it,
with the shared files of `code/assets/slides/`, the plots of the notebook and the mind map, into
`build/companions/slides/chNN/` (`index.html`, `slides_files/`, `plots/`, `figures/`). Stage 06
copies that folder into the site and lists `slides/` among its resources.

**Fix.** Run `.venv/bin/python code/run_all.py` and check `build/companions/slides/chNN/index.html`;
after `quarto render build/site`, check `build/site/_site/slides/chNN/index.html`. Never commit a
rendered deck or a copy of the shared files.

---

## 13. Mermaid diagram shows "Unsupported markdown: list", overflows, or is unreadable

**Symptom.** A node reads "Unsupported markdown: list", a diagram spills off the slide, or labels
are dark-on-dark.

**Cause.** A label starts with `1.`/`2.` (parsed as a list), contains `<br/>` or `\n`, the diagram
has too many nodes for 720p, or a node lacks a `style … color:#fff` line.

**Fix.** Follow the CLAUDE.md mermaid rules: `graph TD|LR` only, `["one-line quoted label"]`, no
numbered lists or line breaks inside nodes, every node styled with a palette fill and `color:#fff`,
≤ 6–8 nodes per slide (split otherwise; prefer `graph LR` on a 16:9 slide). The front matter sets
`mermaid: theme: dark` so edges and edge labels read on the canvas.

**Truncated labels ("Insurance statu", "Healtl").** Live mermaid (`mermaid-format: js`) measures label
widths inside reveal's CSS-scaled slide, so boxes come out ~10% too narrow. The template sets
`mermaid-format: svg` (diagrams rendered at build time in headless Chrome) — keep it.

**Wrapped labels show as faint dots; diagram has big empty bands / slide overflows.** Pandoc reflows
the inlined SVG, adding newlines that `white-space: break-spaces` renders as blank lines, and Quarto
gives every SVG a fixed 960×480 box. `site-brand.scss` collapses label whitespace and
`figure-zoom.html` resizes each `svg[id^="mermaid-figure"]` to its viewBox — keep both templates
verbatim. Labels ≤ ~26 characters stay on one line, which reads best anyway.

---

## 14. The "Open Lecture Slides" badge 404s

**Symptom.** The chapter's badge opens a 404.

**Cause.** The site was not published since the deck was added, or stage 05 did not render it,
so `_site/slides/chNN/` is missing.

**Fix.** Confirm `build/site/_site/slides/chNN/index.html` exists after `quarto render build/site`,
then publish the site and wait a few minutes for GitHub Pages. The chapter never embeds the deck.
---

## 15. A Plotly button is unreadable (white on white)

**Symptom.** The active button of a figure's button row (e.g. "ratio scale") is a white box with
no visible text.

**Cause.** plotly.js paints the ACTIVE `updatemenus` button near-white (`#F4FAFF`, not
configurable). Light text on it vanishes.

**Fix.** `code/slides.py` gives menus light buttons with dark text (`bgcolor #cbd5e1`,
font `#0f172a`), so the active one stays readable. Do not restyle menus to dark in a deck.

---

## 16. Boxes or bands of a figure vanish on the dark canvas

**Symptom.** A model diagram's boxes are white rectangles with unreadable text, or recession bands
are invisible.

**Cause.** The notebook's shapes were drawn for a white page: opaque light fills (`#ecf3fa`) and
translucent dark bands (`#16528c`, opacity 0.12).

**Fix.** `code/slides.py` `fix_shape()` turns opaque light fills into slate panels
(`#1e293b`) and translucent bands into a light tint with an opacity of at least 0.2, including the
`shapes` re-sent by slider steps. If a new kind of shape still fails, extend `fix_shape()` (it
serves every chapter) rather than patching one `.js` file.

---

## 17. Hover labels point at the wrong data

**Symptom.** Hovering a line shows the value of a different point.

**Cause.** CSS scaling of the slide. plotly.js 2.35.2 handles reveal's `transform: scale()`
(verified 2026-10-17 at scales 0.70, 0.90 and 1.125).

**Fix.** Keep plotly.js 2.35.2 (the book's version) in `live-plot.html`. If the version changes,
re-run the hover check of verification Layer D.

---

## 18. A table squeezes its text column into a narrow strip

**Symptom.** In a table with one long text column and several short number columns, the text
column wraps after every word and the slide overflows (Ch2: the "Event, worth \$p" table).

**Cause.** When a pipe-table row is wider than 72 characters, Pandoc sets the column widths from
the dashes in the separator line. `|---|:---:|:---:|` gives every column the same width.

**Fix.** Give the text column more dashes, in proportion:
`|--------------------------------------------------|:-----:|:-----:|`. Or shorten the headers and
move long labels (units, conversion rates) into a row of their own.

---

## 19. Layer D reports "NO CHANGE" for a button that does change the chart

**Symptom.** `interact-check.cjs` flags a style button (Ch2 Fig. 1: "separate lines", a
`restyle` of `stackgroup`), yet the chart visibly changes.

**Cause.** The check compared only the title, the visible traces, the annotations and the y-axis type.

**Fix.** `interact-check.cjs` now also compares every attribute that some slider step or menu
button sets (2026-10-17). If a new kind of control is still flagged, look at its `args` first.

---

## 20. A live figure draws its axes and legend but no lines

**Symptom.** Ch3 Fig. 1: the grid, the buttons and the legend appear, but the plot area is empty.
`deck-shots.cjs` does not flag it, because the SVG layers exist.

**Cause.** The notebook figure used `scattergl` (WebGL), which can draw blank in reveal.js: scaled
slides, headless browsers, and the browser's limit on WebGL contexts in a long deck.

**Fix.** `code/slides.py` turns every `scattergl` trace (also in animation frames) into
`scatter` (2026-10-17). The charts are small enough for SVG. Look at the screenshot of every live
figure: an empty plot area is a failure even when the checks pass.

---

## 21. Extraction fails with `JSONDecodeError` on an animated figure

**Symptom.** `code/slides.py list N` stops at `Plotly.addFrames(`.

**Cause.** Plotly writes the div id of `addFrames` as a single-quoted JavaScript string, which
is not JSON.

**Fix.** The argument parser reads single-quoted strings (2026-10-17, Ch3 Fig. 7).

---

## 22. Layer D flags an animated figure ("NO CHANGE" on its slider and pause button)

**Symptom.** Ch3 Fig. 7 (play button, starting-year slider): `slider0: NO CHANGE`,
`menu0.1 "■": NO CHANGE`.

**Cause.** An animation frame changes the data (x and y), which the snapshot did not compare; the
pause button only stops a running animation.

**Fix.** The snapshot now includes a digest of every trace's x and y, and a pause button
(`animate` to `[null]`) is reported as `pause (skipped)` (2026-10-17).

---

## 23. Layer D hover FAIL on a dense time series

**Symptom.** Ch4 Fig. 3 (1,280 monthly points): `hover FAIL (wanted 441763200000, got
["1983-12-01"])`, one month away from the aimed point.

**Cause.** Neighboring points are less than a pixel apart, so the mouse lands on the next one.
The check required the exact point.

**Fix.** The hover check now compares in axis pixels and accepts up to 2 px; a reveal scaling
offset moves the hover by tens of pixels, so the check still catches it (2026-10-17).

**Dense scatters (Appendix E, 2026-10-18).** In a markers-only scatter of 84 countries, the Netherlands and
Norway sit 2 px apart and their 7 px markers overlap, so the hover reported the neighbour. The check now
accepts 4 px for traces with `mode: "markers"`, and keeps 2 px for lines.

---

## 24. Two-column slide runs into the bottom controls, but Layer B reports no overflow

**Symptom.** Ch4 institutions policy slide: the last bullet of the left column touched the slide
number and menu icons; `deck-shots` said `0 problem slides`.

**Cause.** The content stays inside the 720 px slide, so it is not overflow; it only collides with
the controls in the bottom 40 px.

**Fix.** Look at every screenshot. Keep each policy column to three short bullets (about 12 words
each) under a two-line question card.
