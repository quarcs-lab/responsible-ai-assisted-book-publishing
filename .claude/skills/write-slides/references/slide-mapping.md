<!-- Ported from the write-slides skill of macro102 at commit 1cc99e8. The craft is unchanged;
     the paths, tools and textbook are this book's (issue #29). -->

# Slide mapping (chapter → deck)

How a chapter of the book becomes an assertion-titled, one-idea-per-slide, 3-act lecture deck.
The inputs:

| Input | Path | Gives |
|---|---|---|
| Mind map | `companions/mindmaps/<slug>-v<K>.webp` | the three acts and their branches (the deck's skeleton) |
| Book chapter source | `src/<slug>.qmd` | the prose in our own words, the Model overview (equations, intuition), each figure's Goal, "What to notice" and "Key numbers" |
| Executed notebook | `notebooks/<slug>.ipynb` | the **numbers** (printed outputs, figure titles) and the **live figures** (saved Plotly outputs) |
| Source textbook, if the book follows one | wherever the book keeps it (the sample decks: Jones 2024) | the ideas, the questions, the notation and the equations to check against; the textbook's own examples |
| Live-figure manifest | `.venv/bin/python code/slides.py list N` | one row per plot: id, figure, kind (model/data), website flag, source note |

Read this in Phase 3 (outline) and Phase 5 (writing). It applies `rhetoric-of-decks.md` with the
markdown in `slide-archetypes.md`.

---

## Chapter element → slide → act

| Chapter element | Slide archetype | Act |
|---|---|---|
| The mind map | Title (1): the whole title slide; Recap (14) near the end | — |
| The most striking number of the chapter | Hook (4) | before Act I |
| The three act questions | Agenda (2) | before Act I |
| Each stylized fact with a data figure (Act I) | Question (5) → Live figure (6) → Interpretation (7) | I |
| A common student mistake about a fact (percent vs. points, levels vs. growth, …) | Misconception (11) | I or III |
| The method / the model's structure | Narrative or Key equations (8) | II |
| Each **model** figure | Question + **Predict** (5) → Live figure (6) → Interpretation (7), the prediction answered first | II |
| The Model overview's assumptions and solution | Key equations (8), compressed; full derivation stays in the book | II |
| The Model overview's comparative statics table | Comparative statics (9) | II |
| Long-run / short-run data figures | Question → Live figure → Interpretation | III (or I) |
| A policy the model speaks to (minimum wage, stimulus, interest rates, deficits, trade …) | Policy application (10), 1–3 per deck | III |
| The model's key caveat | Devil's advocate (12) | III |
| Concluding remarks | Key takeaways (13) | III |
| The mind-map Thesis | Closing (15) | end |
| Every figure shown + cited studies | Sources (16) | last |

Each act opens with a Divider (3): Act I `#3498db`, Act II `#8e44ad`, Act III `#2d8659`, named
after the mind map's acts. The deck has exactly three dividers; the Closing uses `.closing`.

### Chapters without model figures (user decision, 2026-10-17)

A measurement or accounting chapter (e.g. Ch2) has data figures only, and its "model" is a set of
identities. Use the arc **Facts → Framework → Uses**:

| Act | Holds |
|---|---|
| I. The facts | every curated data figure, Question → Live figure → Interpretation; a Predict card on 1–3 of them (`slide-archetypes.md §5`) |
| II. The framework | the identities as Key-equation panels, **worked-example tables** with the notebook's numbers (its "model in code" checks), and comparative-statics tables |
| III. Uses and limits | policy applications, misconceptions, a data lesson, the Devil's advocate, takeaways |

Ch2 (43 slides, 5 live plots) is the reference deck for this arc.

---

## Curating the figures

Choose the figures that carry the chapter's main ideas (user decision: a **curated selection**,
not every figure). In Ch1, 8 of the 10 extracted plots were used: Fig. 5 (deficits) and the
world version of Fig. 2 were left out, and the deficits got one line in the speaker notes,
because later chapters treat them in depth. Rules:

- Every model figure of the chapter's main model is in. Data figures are in when they motivate or test the model, or hold a stylized fact the mind map names.
- Prefer the **website** version (sliders, buttons, country menus). Use a plain chart when it
  shows the fact more directly. Ch1 used the monthly U.S. Fig. 2 rather than the ILO world version.
- Every curated figure gets the full sequence: **Question → Live figure → Interpretation**. The
  question slide holds only the question (and, for model figures, the Predict card): no preview
  of the chart's axes, scale, bands or controls. Those belong in the figure slide's notes. A
  figure with two plots (e.g. Fig. 7: long run, then the output gap) gets the sequence twice.
- Log the figures you left out in the SCOPE note, with a reason.

---

## Numbers

Every number on a slide or in the notes comes from the executed notebook: a printed output, a
figure title, or a "What to notice" / "Key numbers" sentence (those were computed when the
notebook was built). Do not type numbers from memory or from the textbook. Where the notebook
corrects the textbook (e.g. U.S. income vs. a century ago: 5.8× in the Maddison data, not "more
than 10"), say so on the slide: it is a teaching moment.

The slides gate checks this floor: every number of a deck must appear in its notebook
(`scripts/checks/slides.py`, rule S3). A number read off a figure, such as a hover value, sits on
a line that ends with `<!-- num: figure figK -->`, and the gate compares it with that figure's
data. The gate cannot tell a right number from one the notebook prints for another reason, so
read the listing of `.venv/bin/python scripts/checks/slides.py --numbers chNN`, which shows the
cell that holds each number.

To list the printed outputs:

```bash
.venv/bin/python - <<'EOF'
import json; nb = json.load(open("notebooks/<slug>.ipynb"))
for i, c in enumerate(nb["cells"]):
    for o in c.get("outputs", []) if c["cell_type"] == "code" else []:
        t = "".join(o.get("text", "")) if o.get("output_type") == "stream" else ""
        if t.strip(): print("--- cell", i); print(t[:600])
EOF
```

---

## Wording and attribution

- Our own words throughout, slides and notes. When the book follows a textbook, use its
  notation and equations, checked against it, and never its sentences. (The macro102 skill ran
  an overlap check against the textbook; this template has none for decks yet, so a reviewer
  reads for it.)
- No textbook figure or equation numbers in titles. Sources, source lines and notes may say
  "Fig. N.k in Jones (2024)". Notebook figures are "Fig. k".
- Every live figure carries a **tiny source line** (archetype 6), written from the manifest's
  `source_note`. Keep the producer, the series codes with links, and "inspired by" (data) or
  "adapted from" (model) Fig. N.k in Jones (2024), with the book link. The **Sources** slide
  lists every figure shown and every study a policy slide cites.
- Policy slides: name contested evidence as contested; cite studies by author and year in the
  notes and on the Sources slide.

---

## Math symbols → LaTeX

On slides, math is LaTeX: `$w^*$`, `$\bar{a}$`, `$\bar{\ell}$`, `$Y^{pot}$`,
`$\bar{w}_{\min}$`, `$\pi_t$`. Never literal Unicode (`w*`, `ā`, `ℓ̄`). Keep styled numbers as
text: `[10 → 11]{.key}`, `[25×]{.bignum}`. Dollar amounts in text need `\$`. Speaker notes stay
plain Unicode (they are read, not typeset). Inside a `.qmd`, write plain LaTeX (single backslashes).
Short-run output is `$\widetilde{Y}\!_t$`, never `$\tilde{Y}_t$`: in the deck's MathJax font the narrow
tilde sits off to the right, over the subscript; `\!` pulls the subscript back under the wide tilde (fixed in Ch9–21, 2026-10-18).
The same holds for hats: write `$\widehat{k}^{\,\alpha-1}$`, never `$\hat{k}$`, whose hat drifts right and collides
with a superscript; avoid `\dot{\hat{k}}` (write the growth rate as `\frac{d\ln\widehat{k}}{dt}`) (Appendix E, 2026-10-18).

---

## Pacing: MB/MC and one idea per slide

Before rendering, read the titles in order: they must tell the chapter's story. Then, slide by
slide: one idea; the title states it; one load-bearing visual (a live figure, an equation panel,
a table, a big number); the rest in the notes. Split a slide that needs "also"; merge two thin
ones. A takeaway card ends every interpretation slide. Length scales with the chapter (Ch1:
43 slides for 8 plots).
