<!-- Ported from the write-slides skill of macro102 at commit 1cc99e8. The craft is unchanged;
     the paths, tools and textbook are this book's (issue #29). -->

# Slide archetypes (Quarto markdown)

The layouts a deck is built from, as copy-paste **Quarto markdown** for `slides.qmd`. Substitute
the ALL-CAPS placeholders. The styling lives in `site-brand.scss`, the engine config in the front
matter (`slides.qmd.tmpl`).

Conventions:

- `##` = a content slide; its heading is the **assertion title** (a full-sentence claim, not a
  topic). `#` = an act divider.
- Speaker notes `::: {.notes} … :::` on nearly every slide (press **S**): what to say, how to read
  the figure, what to ask the room, where students go wrong. Notes are prose and may be long.
- Reveal step by step: `. . .` (a pause), `::: {.incremental}` (a list), `{.fragment}` on a span.
- **Math is LaTeX** (`$w^*$`, `$\bar{a}$`, `$Y^{pot}$`), never literal Unicode on slides; notes may use Unicode.
- **No code anywhere.** No `{python}` or `{.python}` blocks, no Colab pills.
- Our own wording. The notation and equations of the textbook the book follows, if any (the
  sample decks follow Jones 2024), but none of its sentences, and no textbook figure or equation
  numbers in titles (sources and notes may name "Fig. 1.7 in Jones (2024)").
- Numbers only from the executed notebook (see `slide-mapping.md §Numbers`).

---

## 1. Title — front matter only (no body slide)

The title slide is **only the chapter mind map**, full-bleed: no title, subtitle or byline. The
`title-slide.html` partial paints `visual-summary:` as the slide background (`size=contain`).
Clicking it opens the zoom overlay. Fill `title:` and `subtitle:` for the browser tab only.

## 2. Agenda

```markdown
## Three questions for today

::: {.incremental}
- ACT I QUESTION (the facts)
- ACT II QUESTION (the model)
- ACT III QUESTION (long run, short run, policy)
:::

::: {.notes}
…
:::
```

## 3. Act divider

```markdown
# ACT NAME {.divider background-color="#3498db"}

[Act I]{.act}
```

Colours: Act I `#3498db`, Act II `#8e44ad`, Act III `#2d8659`. The act names are the mind map's.

## 4. Hook

A concrete, surprising fact or question that opens the lecture.

```markdown
## ASSERTION THAT HOOKS THE ROOM

[A number or a question]{.bignum}
[What it is, in one line]{.bignum-label}

::: {.notes}
…
:::
```

## 5. Question slide (opens every figure sequence)

```markdown
## THE QUESTION THIS FIGURE ANSWERS, AS A CLAIM OR A QUESTION

[THE QUESTION, IN PLAIN WORDS?]{.question}

::: {.notes}
Ask the room first; collect two or three guesses before moving on.
:::
```

The question stands alone. **Never preview the next chart on the slide**: no "On the next chart
…", "Shaded bands mark …", "The slider chooses …" lines (user decision, 2026-10-17: they distract).
How to read the chart (axes, scale, colours, bands, controls) goes in the speaker notes of the
Live-figure slide.

For a **model** figure, add a prediction (predict-then-reveal). The answer is revealed on the
Interpretation slide, never on the question slide:

```markdown
[If the minimum wage is set at 12, two dollars above $w^* = 10$, what happens to the wage,
employment and unemployment? Write down your guess.]{.predict}
```

A chapter **without model figures** (e.g. Ch2, measurement) puts the Predict card on one to three
**data** figures whose direction is a genuine question for the audience (user decision,
2026-10-17; Ch2: Fig. 3, "has labor's share risen, fallen or stayed flat?"). The other data
figures keep a plain question slide.

## 6. Live figure

The book's own interactive figure, drawn by `live-plot.html` from `plots/<id>.js`. One live
figure per slide. The `<script>` tag must sit on the same slide. The slide carries a
**tiny source line**, written from the manifest's `source_note` (producer and series; "inspired
by" or "adapted from Fig. N.k in Jones (2024)").

```markdown
## SHORT ASSERTION ABOUT WHAT THE CHART SHOWS {.live-figure}

<script src="plots/fig1.js"></script>
<div class="live-plot" data-fig="fig1"></div>

[Data: PRODUCER (SERIES), via SOURCE. Chart inspired by Fig. N.k in Jones (2024), *Macroeconomics*, 6th ed.]{.source-line}

::: {.notes}
How to read it: the axes, the scale, the buttons and sliders. Then what to do live (e.g. "switch
to the linear scale", "move the slider to 12"). Then what to point at.
:::
```

Size variants: `class="live-plot short"` (470 px, when a sentence sits above) and
`class="live-plot tall"` (590 px). Keep the title to one line: the figure needs the room.

## 7. Interpretation (closes every figure sequence)

What the figure shows: the mechanism, the key numbers and one takeaway card. For model figures,
reveal the prediction's answer first.

```markdown
## THE MECHANISM, AS A CLAIM

::: {.incremental}
- FINDING 1 with a [key number]{.key}
- FINDING 2 (why it happens: the mechanism)
- FINDING 3 (a caveat, or what the data cannot tell us)
:::

[ONE-SENTENCE TAKEAWAY.]{.takeaway .fragment}

::: {.notes}
…
:::
```

## 8. Key equations

Assumptions → the equations → the solution, with the algebra compressed into a few fragments.
Full derivations stay in the book: link to the chapter's Model overview in the notes.

```markdown
## THE MODEL IN TWO EQUATIONS, AS A CLAIM

::: {.eqpanel}
$$L^s = \bar{a}\,w + \bar{\ell} \qquad L^d = \bar{f} - w \qquad L^s = L^d$$
:::

. . .

$$w^* = \frac{\bar{f}-\bar{\ell}}{1+\bar{a}} \qquad L^* = \frac{\bar{a}\bar{f}+\bar{\ell}}{1+\bar{a}}$$

[INTUITION IN ONE LINE.]{.takeaway .fragment}
```

## 9. Comparative statics table

```markdown
## WHICH INPUT MOVES WHICH OUTCOME, AS A CLAIM

| A rise in … | wage $w^*$ | employment $L^*$ | which curve moves |
|---|:---:|:---:|---|
| $\bar{f}$ | [↑]{.key} | ↑ | demand shifts right |

[TAKEAWAY.]{.takeaway .fragment}
```

## 10. Policy application (for the public-policy students)

A real policy question, what the model says, and what it leaves out.

```markdown
## POLICY QUESTION, AS A CLAIM

[THE POLICY QUESTION (who decides, what is at stake)]{.policy}

::: {.columns}
::: {.column width="50%"}
### What the model predicts
- …
:::
::: {.column width="50%"}
### What it leaves out
- …
:::
:::

::: {.notes}
Evidence and debate. Name contested findings as contested; cite them in the notes and on the Sources slide.
:::
```

## 11. Misconception

```markdown
## A CLAIM THAT CORRECTS THE MISTAKE

[THE MISTAKEN BELIEF, AS STUDENTS SAY IT]{.myth}

[THE CORRECTION, WITH THE REASON OR A NUMBER]{.fact .fragment}
```

## 12. Devil's advocate

```markdown
## OBJECTION, AS A CLAIM

[A skeptic says: "…"]{.objection}

. . .

[Reply: …]{.rebuttal}

::: {.notes}
…
:::
```

## 13. Key takeaways

```markdown
## WHAT TO REMEMBER FROM THIS CHAPTER

::: {.incremental}
- …  (3–5 points, one per act idea)
:::
```

## 14. Recap — the mind map again

```markdown
## {.recap background-image="figures/mindmap.webp" background-size="contain" background-color="#0f172a"}

::: {.notes}
Walk the three branches in one minute each.
:::
```

## 15. Closing (the thesis)

```markdown
## THE CHAPTER THESIS IN ONE SENTENCE {.closing background-color="#2d8659"}

[Next: CHAPTER N+1 TITLE]{.act}
```

Use `##` and `.closing`, not `#`/`.divider`: the deck has exactly three act dividers.

## 16. Sources (the last slide)

```markdown
## Sources {.sources}

::: {.sources-list}
- **Fig. 1.** Data: … Chart inspired by Fig. 1.1 in Jones (2024).
- **Fig. 6.** Adapted from Fig. 1.6 in Jones (2024).
- **Textbook.** Jones, C. I. (2024). [*Macroeconomics*, 6th ed.](https://wwnorton.com/books/9781324063612). W. W. Norton.
- **Book chapter, with the data, code and every figure.** [{{< book title >}}, Chapter N]({{< book chapter_url >}}).
:::
```

The Sources slide is the one slide whose numbers the slides gate does not read (volumes, issues,
pages); keep its heading class `{.sources}`. The tokens are filled by stage 05: a deck may use the
tokens of its chapter, `title` (the book) and `chapter_url` (the chapter page).

One line per figure shown, with the producers and series codes from the manifest's source note
(links kept), plus any study cited on a policy slide.

## 17. Mermaid diagram (optional)

For a conceptual flow that the chapter has no live figure for. Node fills from the palette
(`style X fill:#3498db,color:#fff`), at most 6 nodes; a table often reads better.
