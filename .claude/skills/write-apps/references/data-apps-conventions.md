# Data Apps conventions

These rules keep the Data Apps page of every chapter the same.
The configuration of Chapter 1 of the sample, `companions/apps/data_apps/ch01.json`, is the model to copy.
The Model Apps page follows the same frame, and [model-apps-conventions.md](model-apps-conventions.md) gives what it adds.

## 1. Page layout (written by `code/apps.py` in stage 05, never by hand)

```
title: Chapter N Data Apps          subtitle: <chapter title>
Explore the data of Chapter N without any code. Every chart below is live: hover over it to read the
values, and use its buttons, menus and sliders to change what it shows.
[← Back to Chapter N: <chapter title>](../notebooks/<slug>.html)
See also: [Chapter N Model Apps](chNN-model-apps.html), the models of the chapter without code.   (only with Model Apps)

## <chapter section>                 (the ## headings of the chapter that hold apps, in order)
### <title>                          (§3)
*<hint>*                             (§4)
<the saved interactive chart>        (the website version; code hidden)
**Sources.** ...                     (the first paragraph of the note of the chapter, verbatim)
```

- **Rendering.** Stage 05 renders the page on its own, in a scratch folder that holds the `_includes/` of the site, because a Quarto book renders only its chapters.
  - Its front matter copies `format.html` from `site/_quarto-format.yml`, with the `_includes/` paths made relative to `apps/`.
  - It leaves out `_includes/book-data.html`, which only the sidebar of the book reads.
  - Its column is 990 pixels wide, so the charts fit without the sidebar, and it has no Code button.
  - Stage 06 copies `apps/` into the site, which lists it under its resources, and the page is in no sidebar.
- **See also.** The page links to the Model Apps page of the chapter when `companions/apps/model_apps/chNN.json` exists, and that page links back.
  The link depends only on whether the other configuration exists, and stage 05 builds every page on every run, so neither page goes stale.
- **The note.** Only the first paragraph of the note cell is copied.
  A chapter may keep "What to notice", hints or "Your turn" in the same cell, and they stay out of the page.

## 2. What counts as a data app

- It is a code cell with a saved Plotly chart, and the first markdown cell after it is a data note, which starts `**Sources.**` or `**Source.** Data`.
- These are the data figures and their extensions, such as "beyond the United States" or the output gap.
- A figure drawn twice, once plain and once as a website version, gives only its website version, the one with menus, buttons and sliders.
  A run of charts before one data note with no website version among them gives every chart of the run.
- A note that starts `**Source.**` in any other way marks a model chart, which goes on the Model Apps page.
  A data chart whose slider moves a parameter of the model (a hybrid, such as Ch 5 Fig. 3) is on both pages.
- Key-numbers tables, widgets and code are never included.
- `.venv/bin/python code/apps.py list data N` prints each app with its section, its figure heading, a suggested `match` line and its controls.

## 3. Titles

- Start with the figure label of the chapter and a colon: `Fig. k: <title>`.
- Keep the figure title of the chapter when the app shows what it says.
- Adjust the title when the app shows more than the figure of the chapter.
  For example, a figure titled "in six countries" with a country menu becomes `Fig. 1: GDP per person across countries`, and "Inflation rates in certain rich countries" becomes `Fig. 3: Inflation rates in rich countries`.
- **Extensions** of a figure, written under a `####` heading:
  - Form: `Fig. k, <the extension in a few words>: <what it shows>`.
  - Examples: `Fig. 2, beyond the United States: employment around the world` and `Fig. 7, the short run: the U.S. output gap`.
  - A second app of the same figure that is not under a `####` heading, such as a changes view, takes the same form: `Fig. 2, changes: <what it shows>`.
- Sentence case, no final period, at most about 70 characters, no code words, and no possessive on a common noun.

## 4. Hints (one line, shown in italics)

- **Length and voice.** One sentence of about 25 words or fewer, in the imperative, addressed to the reader.
- **Controls.** Name the real controls of the chart, in the order a reader meets them, with only these words:
  - "the buttons" (for example "switch between the ratio and linear scale with the buttons");
  - "the menu" ("use the menu to add a group of countries", "pick a country from the menu");
  - "the slider" ("move the slider to change the period");
  - "the small chart under the axis" (a range slider: "drag its handles to zoom in on a period");
  - "the play button" (an animation).
- **Reading tip.** Add one short, true tip from the text of the chapter when it helps.
  It may say what the shaded bands mean or what a negative value means.
  It may also be "hover to read the values" or "click a name in the legend to hide or show it".
- **Never** mention code, Python, widgets, Colab or the page numbers of the textbook.
- **Examples from Chapter 1:**
  - *Switch between the ratio and linear scale, and use the menu to add a group of countries; hover over a line to read its values.*
  - *Move the slider to change the period, and use the menu to add a group of countries.*
  - *Pick a country from the menu (the G20 and OECD members); a value below zero is a surplus.*

## 5. Numbers

A title or hint shows a number only when the notebook holds it or the chart draws it.
The apps gate (`scripts/checks/apps.py`, rule A2) refuses any other number, and `--numbers chNN` lists every number with the places that hold it, its own chart first.
That listing is a floor, because a small number the notebook prints for another reason passes, so read each number beside the place it names.

## 6. Badge

`[![Open Data Apps](https://img.shields.io/badge/Open-Data_Apps-16a085?logo=plotly&logoColor=white)]({{< book data_apps_url >}})`

- It goes on the badge line of the chapter source `src/<slug>.qmd`, after the Lecture Slides badge and before the Model Apps badge.
  The order is Colab · Quiz · Lecture Slides · Data Apps · Model Apps, without the badges a chapter lacks.
- Stage 02 copies the line into the first cell of the notebook, so the badge shows in Colab too.
- The token `data_apps_url` is the address of the page on the site, and the apps gate (rule A3) refuses a chapter that uses it without its configuration.
