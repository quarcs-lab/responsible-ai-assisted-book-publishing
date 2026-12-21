# LOG.md — Working Narrative

A dated, plain-language diary a coauthor can follow **without reading code**. One
bullet per meaningful step; newest date last. Reference commits and issues so a
reader can jump to the detail. This file answers *what happened, in order* (see
`CLAUDE.md` §6).

Template:

```text
## YYYY-MM-DD

- <what I did and what I found, in plain words>. (commit <sha> / issue #N)
```

---

## 2026-12-21

- **The book template begins as a fork of research-102 (D-0001).**
  The owner decided to turn the article template into a template for open, AI-assisted books, modelled on the Macro 102 book.
  This repository was given a fresh history, and its first commit holds the governance core of research-102 at `2efee8b`, byte for byte, and nothing of the Solow study.
  The 103 imported files were compared blob by blob with research-102 at `2efee8b`, and none differs.
  The article files and the 158 earlier commits were moved, not deleted, to two folders beside this one.
  CI is expected to fail on this commit, because the imported gates and workflows still look for `manuscript.tex` and the Solow pipeline.
  The first pull request of the conversion removes that coupling.
- **The core no longer expects an article (#2, D-0002).**
  The imported core still looked for `manuscript.tex`, the number macros, the submission folder and the Solow pipeline, so its tests could not even load.
  This step removed the article gates and tools with their tests, emptied the pipeline runner until the book stages exist, and pointed the prose gates at chapter sources under `src/`.
  With no chapter yet, the style gate reports SKIP rather than a clean result, so a run over nothing cannot pass for a run that found nothing wrong.
  The risk gate now names chapter sources, notebooks, companions and the site and hub skeletons as high risk, and a chapter edit stays high until the chapter gates can tell prose from code.
  The workflow `build-manuscript` became `build-book` with two jobs, `reproduce` was removed, and the ruleset file requires only checks that still exist.
  Verified: pytest reports 424 passed, the prose gates exit 0 with two SKIP lines, and `code/run_all.py --strict` exits 0 after saying that no stage is declared yet.
- **The book has one configuration file (#4, D-0003).**
  `book.yml` now says what the book is: its title and author, its licenses, the public site and hub with their local checkouts, the table of contents, the home-page languages and the copyright-guard switch, all filled with the placeholders of the Sample Book.
  `code/book.py` loads it, and `python code/book.py check` prints a summary or lists every problem at once.
  The tooling environment dropped the analysis stack of the Solow study and now holds only the packages the book tools need, and `.gitignore` dropped the LaTeX build files and now ignores the assembled site, the notebook environment and the private `vault/` folder.
  Verified: pytest reports 458 passed, including 34 tests of the loader; a `book.yml` broken in three places made the check name all three and exit 1, and the restored file passes.
- **The notebooks have their own environment, pinned to Colab (#7, D-0004).**
  Google publishes the packages of the Colab runtime in `googlecolab/backend-info`, and `code/tools/nbenv.py pin` read its commit `443fd747` of 2026-12-17: Python 3.13.18, numpy 2.4.6, pandas 2.2.3, plotly 5.24.1, ipywidgets 7.7.1 and ipykernel 6.17.1.
  It wrote those pins and the full Colab freeze as constraints, and compiled a hash lock of 87 packages; `build` then created `.venv-nb/` with Python 3.13.11 and registered its kernel inside that folder.
  The supply-chain audit now covers the notebook lock too, and it ignores one advisory in Colab's ipython by name, with the reason beside it.
  Verified: pytest reports 480 passed, including a notebook executed on the built kernel that printed the pinned versions; a pin changed by hand made `nbenv.py check` name it and exit 1; pip-audit and zizmor pass locally.
  Still to do by a human: run `nbenv.py probe` in a fresh Colab notebook and pass its output to `nbenv.py compare`, which confirms the pins against the live runtime.
