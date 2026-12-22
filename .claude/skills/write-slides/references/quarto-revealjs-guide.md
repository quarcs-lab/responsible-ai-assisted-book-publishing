# Quarto reveal.js guide

How a deck is built, and what every setting does.
A deck is written as one `.qmd` and rendered by the Quarto CLI (the version CI pins, `quarto` on PATH) into a standalone reveal.js deck.
The book render never renders a deck: stage 05 does, and stage 06 copies the result into the site, whose `_quarto.yml` lists `slides/` among its resources.
The guide comes from the write-slides skill of macro102 at commit 1cc99e8, with the files and the render of this book (issue #29).

## The files and the render

| File | Role | Where it comes from |
|---|---|---|
| `slides.qmd` | the deck: its front matter sets the engine, its body holds the slides | `companions/slides/chNN/slides.qmd`, the only file committed for a deck; its tokens are filled before the render |
| `_quarto.yml` | `project: type: default`, so the deck renders as a project of its own | `code/assets/slides/_quarto.yml` |
| `site-brand.scss` | the theme: the dark canvas `#0f172a`, light text, the fills of the three acts, and the classes of the archetypes (`.live-plot`, `.source-line`, `.question`, `.predict`, `.policy`, `.myth`/`.fact`, `.eqpanel`, `.sources-list`, `.takeaway`) | `code/assets/slides/` |
| `title-slide.html` | the partial that paints `visual-summary:` (the mind map) as the full-bleed title slide, or a text title when there is none | `code/assets/slides/` |
| `live-plot.html` | loads plotly.js 2.35.2 (with SRI) and draws each `.live-plot` from `window.DECK_PLOTS` when its slide is shown | `code/assets/slides/` |
| `figure-zoom.html` | the click-to-zoom overlay for the mind map and any `<img>` | `code/assets/slides/` |
| `figures/mindmap.webp` | the newest `companions/mindmaps/<slug>-v<K>.webp` | copied when the deck names this path |
| `plots/<id>.js`, `plots/manifest.json` | the live figures of the notebook, re-themed for the dark canvas | written by `code/slides.py` |

Stage 05 writes these files into a scratch folder and runs `quarto render slides.qmd` there.
It keeps `index.html`, `slides_files/` (reveal.js, its plugins and libraries, about 8 MB), `plots/` and `figures/`, and writes them to `build/companions/slides/chNN/`.
It is a pure Pandoc render: no kernel and no code.

```bash
.venv/bin/python code/run_all.py                      # every stage, with the cache
.venv/bin/python code/05_companions.py                # stage 05 alone
.venv/bin/python code/slides.py list N                # the plots of chapter N, writing nothing
```

## Why not embed-resources (single file)

`embed-resources: true` would inline everything into one file, but RevealChalkboard does not work with self-contained output, and `quarto render` fails.
The deck therefore ships as `index.html` and `slides_files/`.
The live figures load from `plots/*.js` with plain `<script>` tags, which also work from `file://`, where JSON loaded with `fetch` would not.

## Front-matter settings (in `slides.qmd`)

The tested block is `templates/slides.qmd.tmpl`.
Its key settings:

- `output-file: index.html`.
- `theme: [default, site-brand.scss]`; `template-partials: [title-slide.html]`; `include-after-body: [live-plot.html, figure-zoom.html]`.
- `visual-summary: "figures/mindmap.webp"`, `visual-summary-bg: "#0f172a"`, and no author or date: the title slide is the mind map alone.
- `auto-stretch: false`, because auto-stretch would resize the live-plot divs, which size themselves.
- `center: true`, `width: 1280`, `height: 720`, `slide-number: c/t`, `transition: fade`.
- `menu`, `chalkboard`, `overview`, `preview-links`, `progress`, `history`: all on.
- `mermaid-format: svg` and `mermaid: theme: dark`, only if the deck draws a diagram.
- Math: MathJax, the default of Quarto, and never `html-math-method: katex` (`render-and-fix.md`, section 7).

## Features and their keys

| Feature | Key |
|---|---|
| Menu | **M** |
| Chalkboard / chalk | **B** / **C** |
| Speaker view (notes) | **S** |
| Overview | **O** / **Esc** |
| Full screen | **F** |
| All shortcuts | **?** |

## Authoring mechanics

- `##` is a content slide (an assertion title); `#` is an act divider, exactly three of them (`slide-archetypes.md`).
- A live figure is `<script src="plots/figK.js"></script>` and `<div class="live-plot" data-fig="figK"></div>` on one slide, then a `[…]{.source-line}`; add `{.live-figure}` to the heading.
- Math is LaTeX on the slides; the notes may use Unicode (`slide-mapping.md`, Math).
- Columns: `::: {.columns}` and `::: {.column width="50%"}`.
- Notes: `::: {.notes} … :::`.
- Reveals: `. . .`, `::: {.incremental}`, `{.fragment}`.
- Tokens: `{{< book title >}}`, `{{< book chapter_url >}}` and the tokens of the chapter, such as `{{< book colab_url >}}`.
- A line that quotes the values of a figure ends with `<!-- num: figure figK -->`.
- No code block: the smoke test and the slides gate (S1) both fail on one.

## Linking from the chapter

The chapter shows the badge `[![Open Lecture Slides](https://img.shields.io/badge/Open-Lecture_Slides-8e44ad?logo=revealdotjs&logoColor=white)]({{< book slides_url >}})` after its quiz badge.
The deck is not embedded in the chapter page; the badge opens it at `<site>/slides/chNN/`.
The hub, `llms.txt` and `ai/book.json` name the deck as well, so a reader or an assistant finds it from either side.

## PDF handout (by hand, not built)

Open the deck, add `?print-pdf` to its address, then Print and Save as PDF (landscape, no margins, background graphics on).
In print mode, `live-plot.html` draws every plot at once.
The same from a shell:

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu \
  --no-pdf-header-footer --run-all-compositor-stages-before-draw --virtual-time-budget=60000 \
  --print-to-pdf=deck.pdf "file://$PWD/build/companions/slides/chNN/index.html?print-pdf&pdfSeparateFragments=false"
```

## Viewing the deck

`open build/companions/slides/chNN/index.html` works from `file://`.
If an asset is blocked, serve the folder with `python3 -m http.server -d build/companions/slides/chNN 8000` and open `http://localhost:8000/`.
No other server is needed, because the plots load from plain script tags.
