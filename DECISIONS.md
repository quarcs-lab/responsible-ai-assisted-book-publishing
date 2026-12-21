# DECISIONS.md — Methodological Decision Log

Append **one entry per methodological choice that has a defensible alternative**
(sample, variable construction, estimator, controls, a cleaning rule). This file
answers *why the analysis is the way it is*. It is a **map for a human to
verify**, not proof that a choice is correct (see `CLAUDE.md` §6).

Newest entries at the bottom. **Never rewrite history** — if a later decision
overturns an earlier one, add a new entry and mark the old one *Superseded*.

---

## Entry template (copy this)

```text
## D-000N: <short title of the decision>

- **Date:** YYYY-MM-DD
- **Status:** Proposed | Accepted | Superseded by D-000M
- **Decision:** <what was chosen, in one sentence>
- **Context / question:** <the fork in the road this resolves>
- **Alternatives rejected:**
  - <alternative A> — <why not>
  - <alternative B> — <why not>
- **Rationale:** <why this choice, given the question>
- **Confidence:** High | Medium | Low — <what evidence would change it>
- **Trail:** commit <sha>, issue #<N>, PR #<M>, script `code/<file>.py`
```

---

<!-- Decisions are appended below as the analysis develops. -->

## D-0001: The book template is an independent fork of research-102 at 2efee8b, with fresh history

- **Date:** 2026-12-21
- **Status:** Accepted
- **Decision:** This repository starts as a separate template for open books, whose first commit imports the governance core of `quarcs-lab/responsible-ai-assisted-research-102` at commit `2efee8b` byte for byte and carries none of its 158 earlier commits.
  From here on the core evolves on its own, and an improvement made in research-102 reaches this template only when someone ports it by hand.
- **Context / question:** The owner wants the verification machinery of the research template for publishing open, AI-assisted books modelled on the Macro 102 book, whose shape differs from a single article.
  That book is a Quarto book of notebooks, written in a private authoring repository and published through two public sites.
  The question was whether the book should live beside the article in one template, inherit the core through `scripts/template/upgrade.py`, or stand alone.
- **Alternatives rejected:**
  - One template with an article mode and a book mode: every gate, workflow and guide would carry both pipelines, and every change would have to be checked against both.
  - An article template with a book as a companion output: it keeps the article as the main product, while the owner wants the book to be the product.
  - A shared core pulled from research-102 with `upgrade.py`: the book core must rename article files in the gates, the workflows and the guides, and every such edit would surface as a conflict on each upgrade.
  - Keeping the 158 commits of research-102: that history describes a Solow study this repository no longer holds, and it stays intact in research-102 itself.
- **Rationale:** A fork lets the gates and the guides name book files directly, and starting from the exact core of a known commit means the first diff a reviewer reads is the conversion itself.
  The import was checked blob by blob, and all 103 staged files have the same git blob identifier as the matching path in research-102 at `2efee8b`.
  The article files and the old history were moved outside the repository, to `../responsible-ai-assisted-book-publishing.article-backup/` and `../responsible-ai-assisted-book-publishing.git-backup`, rather than deleted.
- **Confidence:** Medium.
  The cost of the fork is drift, and porting by hand becomes a burden if research-102 keeps changing parts of its core that a book project also needs.
  If that happens, a shared core layer between the two templates deserves a second look.
- **Trail:** this commit, the initial import, which holds every path that `.template/manifest.toml` names as core, core-marked or advise, plus `LICENSE`, `requirements.txt` and `data/STORE.lock`.
  The conversion plan follows in a tracking issue, filed once the GitHub repository exists.
