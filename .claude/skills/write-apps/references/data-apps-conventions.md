# Data Apps conventions

These rules keep every chapter's Data Apps page the same. Chapter 1 (`data_apps/ch01.json`, published 2026-10-19) is the model to copy.

## 1. Page layout (written by `build_data_apps.py`, never by hand)
```
title: Chapter N Data Apps          subtitle: <chapter title>
Explore the data of Chapter N without any code. Every chart below is live: hover over it to read the
values, and use its buttons, menus and sliders to change what it shows.
[← Back to Chapter N: <chapter title>](../notebooks/<slug>.html)
See also: [Chapter N Model Apps](chNN-model-apps.html), the chapter's models without code.   (only with Model Apps)

## <chapter section>                 (the chapter's own ## headings, only those holding apps, in order)
### <title>                          (§3)
*<hint>*                             (§4)
<the saved interactive chart>        (the website version; code hidden)
**Sources.** ...                     (copied verbatim from the chapter: the note cell's first paragraph)
```
- **Rendering.** The page is rendered on its own, because a Quarto book renders only its chapters.
  - Its front matter copies the book's `format.html` from `_quarto.yml`, with the `_includes/` paths made relative.
  - `body-width` is 990px, so the charts fit without the sidebar.
  - `publish.sh` renders `apps/*.ipynb` before the book, and `_quarto.yml` lists `apps/` as a resource.
  - The page is not in the sidebar and has no navbar.
- **See also** (2026-10-19): the page links to the chapter's Model Apps page (`/write-model-apps`) when `write-model-apps/model_apps/chNN.json` exists, and that page links back. The link depends only on whether the config exists. So when either config is first written, rebuild the other page too; `check.py` reports it stale otherwise.
- **The note:** only the first paragraph of the note cell is copied (`note_text`). In some chapters (e.g. 12 and 15), "What to notice", hints and "Your turn" share the note's cell, and they stay out of the page.

## 2. What counts as a data app
- It is a code cell with a saved Plotly chart, followed **directly** by a markdown cell starting `**Sources.**`.
- These are the data figures and their extensions, such as "Beyond the United States" or the output gap.
- They are always the website version, the one with menus, buttons and sliders. When a figure has both a plain chart and a website version, the plain one has no Sources note right after it, so it is skipped.
- Model figures end with `**Source.** Adapted from Fig. … in Jones (2024)` and are never included. They go on the Model Apps page (`/write-model-apps`). A data chart whose slider moves a model parameter (a "hybrid", e.g. Ch5 Fig. 3) is on both pages.
- Key-numbers tables, widgets and code are never included.

## 3. Titles
- Start with the chapter's figure label and a colon: `Fig. k: <title>`.
- Keep the chapter's figure title when the app shows what it says.
- Adjust the title when the app shows more than the textbook figure. For example, a figure titled "in six countries" with a country menu becomes `Fig. 1: GDP per person across countries`, and "Inflation rates in certain rich countries" becomes `Fig. 3: Inflation rates in rich countries`.
- **Extensions** of a figure, written under a `####` heading:
  - Form: `Fig. k, <the extension in a few words>: <what it shows>`.
  - Examples: `Fig. 2, beyond the United States: employment around the world` and `Fig. 7, the short run: the U.S. output gap`.
  - A second app of the same figure that is not under a `####` heading, such as a changes view, follows the same form: `Fig. 2, changes: <what it shows>`.
- Sentence case, no final period, at most ~70 characters, and no code words.

## 4. Hints (one line, shown in italics)
- **Length and voice:** one sentence of about 25 words or fewer, in the imperative, addressed to the reader.
- **Controls:** name the chart's real controls, in the order a reader meets them, using only these words:
  - "the buttons" (e.g. "Switch between the ratio and linear scale with the buttons");
  - "the menu" (e.g. "use the menu to add a group of countries" / "pick a country from the menu");
  - "the slider" (e.g. "move the slider to change the period");
  - "the small chart under the axis" (a rangeslider: "drag its handles to zoom in on a period");
  - "the play button" (animations).
- **Reading tip:** add one short, true tip taken from the chapter's text when it helps: what shaded bands mean, what a negative value means, "hover to read the values", or "click a name in the legend to hide or show it".
- **Never** mention code, Python, widgets, Colab or the textbook's page numbers.
- **Chapter 1 examples:**
  - *Switch between the ratio and linear scale, and use the menu to add a group of countries; hover over a line to read its values.*
  - *Move the slider to change the period, and use the menu to add a group of countries.*
  - *Pick a country from the menu (the G20 and OECD members); a value below zero is a surplus.*

## 5. Badge
`[![Open Data Apps](https://img.shields.io/badge/Open-Data_Apps-16a085?logo=plotly&logoColor=white)](https://quarcs-lab.github.io/macro102-site/apps/chNN-data-apps.html)`
- It goes at the end of the Colab badge line, before the Model Apps badge if there is one. So the order is Colab · Lecture Slides · Data Apps · Model Apps. The badge line sits below the chapter's mind map (title → mind map → badges, 2026-10-19).
- `set_apps_badge` re-appends both apps badges as Data, then Model, whichever of the two builds runs last. `check.py` fails on any other order.
- It is written to both the `src/` `.qmd` and the notebook's first cell, so it shows in Colab too.
- `/write-slides`' `link_deck.py` re-appends its own badge. Run an apps build after it.


## Bolivia in every data chart (user decision, 2026-11-18)

Every data chart offers Bolivia, but never draws it by default. When you write or rewrite a chart, follow
`/write-bolivia-data` and its `reference/conventions.md`:
- every Bolivia trace is named "Bolivia...", carries `meta="BOL"` and starts `visible="legendonly"` (or `False` in a menu or slider step that is not active);
- U.S.-only charts get a hidden Bolivian counterpart, or a labeled proxy; a different scale goes on a hidden second axis;
- the data come from `data/chNN/bolivia.csv` or from Bolivian rows merged into the chapter files (`merges/chNN.py`); a full `build_data.py` rerun drops the merged rows, so re-run `merge_bolivia.py N` afterwards;
- the `**Sources.**` note names the Bolivian source in one added sentence, and `config/inventory/chNN.yaml` lists the chart (the public guide `apps/bolivia-data.html` is built from it);
- `check_bolivia.py N` must PASS. On any page, `?show=BOL` draws Bolivia (`_includes/show-country.html`).
