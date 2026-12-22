# Model Apps conventions

These rules keep every chapter's Model Apps page the same. Chapter 5 (`model_apps/ch05.json`, the pilot of 2026-10-19) is the model to copy. Where a rule says "as in Data Apps", see `../write-data-apps/reference/conventions.md`.

## 1. Page layout (written by `build_model_apps.py`, never by hand)
```
title: Chapter N Model Apps         subtitle: <chapter title>
Explore the models of Chapter N without any code. Every chart below is live: move its slider to change
one part of the model and watch the curves respond, and hover over a line to read its values.
[← Back to Chapter N: <chapter title>](../notebooks/<slug>.html)
See also: [Chapter N Data Apps](chNN-data-apps.html), the chapter's data without code.   (only with Data Apps)

## <chapter section>                 (the chapter's own ## headings, only those holding apps, in order)
### <title>                          (§3)
*<hint>*                             (§4)
$$ <equation> $$ …                   (§5; then the optional "where" line)
<the saved interactive chart>        (the website version; code hidden)
**Takeaway.** <2–3 sentences>        (§6)
**Source.** ...                      (the chapter's note, its first paragraph, verbatim)
```
- **Rendering:** as in Data Apps (§1 there). The page is rendered on its own, with the book's `format.html` and `body-width` 990px, and has no "Code" button. `publish.sh` renders `apps/*.ipynb` before the book, and `_quarto.yml` lists `apps/` as a resource. The page is not in the sidebar.
- **See also:** each page links to the other page when the other skill has a config for the chapter (`data_apps/chNN.json` ↔ `model_apps/chNN.json`). The link depends only on whether the config exists, not on the build order. So when a config is first written, rebuild the other page too (`check.py` reports it stale otherwise).
- **The note:** only the first paragraph of the note cell is copied. In some chapters (e.g. 12 and 15), "What to notice", hints and "Your turn" share the note's cell. They never reach the page. An "equation (n)" in the note (e.g. Ch7's present-value chart) becomes a link to the chapter's Model overview, "[equation (n)](…#model-overview) of the chapter", because the page shows no tag numbers.

## 2. What counts as a model app
- **Chart and note.** A model app is a code cell with a saved Plotly chart. Its note is the first markdown cell after it. The code cells right after the chart (a second chart, a key-numbers cell) share that note and are skipped, the same walk as Data Apps.
- **Model charts (always in).** The note starts `**Source.**` and is not `**Source.** Data: …`:
  - the adapted model figures (`**Source.** Adapted from Fig. N.k in Jones (2024)…`), including live mini-models of conceptual figures (Ch1 Fig. 6) and `####` extensions (Ch7's bathtub model);
  - our own illustrative model charts (`**Source.** Our own calculation…`, e.g. Ch7's present-value chart).
  - These must each match one config entry. The script fails otherwise.
- **Hybrids (judged).** These are data charts (`**Sources.**` or `**Source.** Data:`) that are on the page only when the config lists them.
  - **The rule:** include a data chart when its slider moves a parameter of the chapter's model and the chart draws the model's line or prediction against the data.
  - **Leave out** sliders that pick a period, a country, an episode, a threshold or a view.
  - `--list` prints the candidates. The verdicts of the 2026-10-19 rollout:
    - **in:** Ch3 F5 (growth rate of the line), Ch4 F5 (α), Ch5 F3 (d), Ch8 F4 (g_Y), Ch9 F7 (ν), Ch9 F8 (Okun slope), Ch13 F16 and Ch14 F4 (r̄), Ch17 F3 (dividend growth g in the P/E model), Ch18 F6 (the deficit cut in the debt-dynamics projection, drawn from the actual debt ratio);
    - **out:** Ch2 F3 (the trend's start year), Ch4 F6 (picks a country), Ch8 F2 (an inflation threshold).
  - Ch8 and Ch18 have no model figures, so their pages hold only their hybrid.
  - A hybrid stays on the Data Apps page too.
- **Never included:** key-numbers tables, Colab-only widgets (practice-problem `interact` cells have no saved chart), and code.

## 3. Titles
- The same form as Data Apps §3: `Fig. k: <title>`, with `Fig. k, <extension>: <what it shows>` for `####` extensions and second apps of a figure.
- Keep the chapter's figure title when it names what the app shows. Sentence case, no final period, at most ~70 characters, no code words.
- **Hybrids:** the title points at the model, e.g. `Fig. 3: The Solow model's prediction for capital across countries`.
- **Own illustrative charts** sit under a figure heading but are not that figure. Name them by what they show, e.g. `Fig. 8, present value: what 45 years of wages are worth today`.

## 4. Hints (one line, shown in italics)
- The same voice and length as Data Apps §4: one sentence of about 25 words or fewer, in the imperative.
- **Controls:** name only the controls the website chart really has, never the Colab-only sliders the chapter's prose may mention (e.g. "drag $k_0$"). Use these words:
  - "the slider" (say what it changes: "Move the slider to raise the investment rate");
  - "the buttons" (e.g. "switch between the ratio and linear scale with the buttons").
- **What to watch:** add what to look at as the slider moves, e.g. "watch where the curves cross", "watch the gap between the two lines".
- **Never** mention code, Python, widgets, Colab or page numbers.
- **Example:** *Move the slider to change the investment rate, and watch the steady state $k^*$ move along the axis.*

## 5. Equations
- 1–3 display equations that draw the figure, in the chapter's own notation (Jones's symbols, bars on parameters), taken from the chapter's Model overview or figure section.
- The config holds the LaTeX without `$$`. The page adds them. Each list item becomes one display equation.
- **No tag numbers:** no `\tag{}`, no "equation (3)" anywhere on the page. The page stands alone.
- **Optional `where`:** one plain line that defines the symbols a reader needs, e.g. `where $\bar{s}$ is the investment rate and $\bar{d}$ the depreciation rate.`
- Keep each equation short enough to read on a phone. Long ones scroll sideways on their own, but avoid them.

## 6. Takeaway
- 2–3 sentences: what the slider does in the model (the mechanism), and what the model predicts.
- **True at every slider step.** Check the steps that reverse the experiment (e.g. a new rate below the old one) and the step that changes nothing. Then say what happens on both sides, or word it so that it holds for all steps.
- Plain words, at most one inline equation (symbols such as $k^*$ are fine), no code words, no tag numbers, and no numbers that hold only at one step.
- **Hybrids:** say what the model predicts and how the data compare, in a way that holds over the slider's range.

## 7. Badge
`[![Open Model Apps](https://img.shields.io/badge/Open-Model_Apps-e67e22?logo=plotly&logoColor=white)](https://quarcs-lab.github.io/macro102-site/apps/chNN-model-apps.html)`
- It goes at the end of the Colab badge line, after the Data Apps badge. The order is Colab · Lecture Slides · Data Apps · Model Apps, without the badges a chapter lacks. The badge line sits below the chapter's mind map.
- It is written to both the `src/` `.qmd` and the notebook's first cell, so it shows in Colab too.
- `set_apps_badge` (in `build_data_apps.py`) always re-appends the apps badges as Data, then Model, whichever of the two builds runs last. `/write-slides`' `link_deck.py` re-appends its own badge at the end, so run an apps build after it. `check.py` fails on any other order.


## Bolivia in every data chart (user decision, 2026-11-18)

Every data chart offers Bolivia, but never draws it by default. When you write or rewrite a chart, follow
`/write-bolivia-data` and its `reference/conventions.md`:
- every Bolivia trace is named "Bolivia...", carries `meta="BOL"` and starts `visible="legendonly"` (or `False` in a menu or slider step that is not active);
- U.S.-only charts get a hidden Bolivian counterpart, or a labeled proxy; a different scale goes on a hidden second axis;
- the data come from `data/chNN/bolivia.csv` or from Bolivian rows merged into the chapter files (`merges/chNN.py`); a full `build_data.py` rerun drops the merged rows, so re-run `merge_bolivia.py N` afterwards;
- the `**Sources.**` note names the Bolivian source in one added sentence, and `config/inventory/chNN.yaml` lists the chart (the public guide `apps/bolivia-data.html` is built from it);
- `check_bolivia.py N` must PASS. On any page, `?show=BOL` draws Bolivia (`_includes/show-country.html`).
