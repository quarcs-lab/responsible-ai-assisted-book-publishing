# Model Apps conventions

These rules keep the Model Apps page of every chapter the same.
The configuration of Chapter 5 of the sample, `companions/apps/model_apps/ch05.json`, is the model to copy.
Where a rule says "as in Data Apps", see [data-apps-conventions.md](data-apps-conventions.md).

## 1. Page layout (written by `code/apps.py` in stage 05, never by hand)

```
title: Chapter N Model Apps         subtitle: <chapter title>
Explore the models of Chapter N without any code. Every chart below is live: move its slider to change
one part of the model and watch the curves respond, and hover over a line to read its values.
[← Back to Chapter N: <chapter title>](../notebooks/<slug>.html)
See also: [Chapter N Data Apps](chNN-data-apps.html), the data of the chapter without code.   (only with Data Apps)

## <chapter section>                 (the ## headings of the chapter that hold apps, in order)
### <title>                          (§3)
*<hint>*                             (§4)
$$ <equation> $$ …                   (§5; then the optional "where" line)
<the saved interactive chart>        (the website version; code hidden)
**Takeaway.** <2–3 sentences>        (§6)
**Source.** ...                      (the first paragraph of the note of the chapter, verbatim)
```

- **Rendering** and **See also** work as in Data Apps.
- **The note.** Only the first paragraph of the note cell is copied.
  An "equation (n)" in the note becomes a link to the Model overview of the chapter, "[equation (n)](…#model-overview) of the chapter", because the page shows no tag numbers.

## 2. What counts as a model app

- **Chart and note.** A model app is a code cell with a saved Plotly chart, and its note is the first markdown cell after it.
  The code cells right after the chart, such as a second chart or a key-numbers cell, share that note and are skipped, the same walk as Data Apps.
- **Model charts (always in).** The note starts `**Source.**` and is not `**Source.** Data`:
  - the adapted model figures (`**Source.** Adapted from Fig. N.k in …`), including a live mini-model of a conceptual figure (Ch 1 Fig. 6) and the `####` extensions;
  - our own illustrative model charts (`**Source.** Our own calculation…`).
  - Each must match one entry of the configuration, and stage 05 refuses the configuration otherwise.
- **Hybrids (judged).** These are data charts that are on the page only when the configuration names them.
  - **The rule.** Include a data chart when its slider moves a parameter of the model of the chapter and the chart draws the line or prediction of the model against the data.
  - **Leave out** a slider that picks a period, a starting year, a country, an episode, a threshold or a view.
  - `code/apps.py list model N` prints the candidates, without the sliders that pick a period, a year or a place.
  - In the sample, Ch 5 Fig. 3 (the depreciation rate) is in, and the starting-year sliders of Ch 5 Figs. 8 and 9 are out.
  - A hybrid stays on the Data Apps page too.
- **Never included:** key-numbers tables, widgets that only Colab draws (a practice-problem `interact` cell has no saved chart), and code.

## 3. Titles

- The same form as Data Apps: `Fig. k: <title>`, with `Fig. k, <extension>: <what it shows>` for a `####` extension and for a second app of a figure.
- Keep the figure title of the chapter when it names what the app shows.
  Sentence case, no final period, at most about 70 characters, no code words, and no possessive on a common noun.
- **Hybrids.** The title points at the model, as in `Fig. 3: The prediction of the Solow model for capital across countries`.
- **Own illustrative charts** sit under a figure heading but are not that figure, so name them by what they show.

## 4. Hints (one line, shown in italics)

- The same voice and length as Data Apps: one sentence of about 25 words or fewer, in the imperative.
- **Controls.** Name only the controls the website chart really has, never the Colab sliders the prose of the chapter may mention (such as "drag $k_0$").
  Use these words:
  - "the slider" (say what it changes: "move the slider to raise the investment rate");
  - "the buttons" (for example "switch between the ratio and linear scale with the buttons").
- **What to watch.** Add what to look at as the slider moves, such as "watch where the curves cross" or "watch the gap between the two lines".
- **Never** mention code, Python, widgets, Colab or page numbers.
- **Example:** *Move the slider to change the investment rate; watch where the two curves cross and how tall the green net-investment bar is.*

## 5. Equations

- One to three display equations that draw the figure, in the notation of the chapter (bars on parameters), taken from its Model overview or its figure section.
- The configuration holds the LaTeX without `$$`, and the page adds them, one display equation for each item of the list.
- **No tag numbers.** No `\tag{}` and no "equation (3)" anywhere on the page, which stands alone; stage 05 refuses a `\tag`.
- **The optional `where` line.** One plain line that defines the symbols a reader needs, such as `where $\bar{s}$ is the investment rate and $\bar{d}$ the depreciation rate.`
- Keep each equation short enough to read on a phone; a long one scrolls sideways on its own, but avoid it.
- The apps gate does not read math, so check every number inside an equation or a `where` line against the notebook by hand.

## 6. Takeaway

- Two or three sentences: what the slider does in the model (the mechanism), and what the model predicts.
- **True at every slider step.** Check the steps that reverse the experiment (a new rate below the old one) and the step that changes nothing.
  Then say what happens on both sides, or word it so that it holds at every step.
  `code/apps.py list model N` prints the steps of every slider.
- Plain words, at most one inline equation (a symbol such as $k^*$ is fine), no code words, no tag numbers, and no number that holds at one step only.
- Each number must be one the notebook holds or the chart draws, which the apps gate checks (rule A2).
- **Hybrids.** Say what the model predicts and how the data compare, in a way that holds over the whole range of the slider.

## 7. Badge

`[![Open Model Apps](https://img.shields.io/badge/Open-Model_Apps-e67e22?logo=plotly&logoColor=white)]({{< book model_apps_url >}})`

- It goes last on the badge line of the chapter source, after the Data Apps badge.
  The order is Colab · Quiz · Lecture Slides · Data Apps · Model Apps, without the badges a chapter lacks.
- Stage 02 copies the line into the first cell of the notebook, so the badge shows in Colab too.
- The apps gate (rule A3) refuses a chapter that uses the token `model_apps_url` without its configuration.
