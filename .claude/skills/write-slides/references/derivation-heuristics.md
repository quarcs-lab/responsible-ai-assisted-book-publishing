# Derivation heuristics (no interview)

`/write-slides N` runs without an interview: the brief below is fixed, so the skill derives the deck from the chapter without asking.
The only question of a run is whether to overwrite a deck that exists (SKILL.md, step 0).
A book that wants another brief edits this table once, and every later deck follows it.
The brief comes from the write-slides skill of macro102 at commit 1cc99e8, and the sample decks follow it (issue #29).

## Fixed brief

| Choice | Value |
|---|---|
| Audience | the readers of the book and the students of a course that uses it; one deck for both |
| Focus | concepts, interpretation and teaching; **no code** |
| Figures | the live figures of the chapter, a curated selection |
| Per figure | question (with a Predict card for a model figure), then the live figure with a tiny source line, then the interpretation |
| Teaching features | predict-then-reveal, policy applications, misconceptions, a Devil's-advocate objection; no quiz (the chapter has its own) |
| Math | the key equations with their intuition; the full derivations stay in the chapter |
| Arc | three acts: the facts, the model, and its uses (long run, short run, policy); without model figures, Facts, Framework and Uses (`slide-mapping.md`) |
| Predict cards | before every model figure; in a chapter without model figures, on one to three data figures |
| Title slide | the mind map alone (no name, affiliation or date) |
| Notes | full speaker notes on nearly every slide |
| Length | scales with the chapter |
| Theme | the dark theme of `code/assets/slides/site-brand.scss` |

## From the mind map to the deck

1. The three acts of the mind map are the three dividers, with the same names.
2. Each branch of Act I with a figure becomes a figure sequence; a branch without one becomes a narrative or misconception slide.
3. The branches of Act II become the model slides.
   In order: the method (if the chapter has one), the structure of the model, each model figure, the key equations, the comparative statics, and the extension.
4. The branches of Act III become the long-run and short-run sequences, the policy applications, the Devil's advocate, the takeaways, the Recap, the Closing and the Sources slide.
5. If the chapter needs a slide that the mind map lacks, say so in the report, so that the next version of the map can add the branch.

## Content sources, in order of authority

1. **Numbers**: the executed notebook only, and the slides gate checks it.
2. **Ideas and equations**: the Model overview of the chapter, checked against the textbook the book follows, if any (notation, signs, assumptions).
   Where they differ, follow the textbook for notation and the notebook for data.
3. **Questions and examples**: the chapter and its textbook, always in our own words.
4. **Policy evidence**: well-known published studies only, cited by author and year in the notes and on the Sources slide, and presented as contested where they are.
   Never invent a study or a number.

## SCOPE note (printed, no approval gate)

Before writing, print one line per slide: `NN  archetype · assertion title`.
Then list the figures left out, each with a reason, and the policy questions chosen.
Then write the deck.

## When to stop and ask

Stop only when an input is missing or contradictory.
That means no executed notebook, no mind map, or no `website` cell for a model figure.
It also means a mind map whose acts contradict the chapter, or a figure whose numbers disagree with the prose of the notebook.
Otherwise decide, and record the decision in the report.
