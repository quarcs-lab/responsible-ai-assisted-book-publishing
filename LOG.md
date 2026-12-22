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
- **Chapters now become executed notebooks (#9, D-0005).**
  A chapter source in `src/` is built into a notebook by stage 02 and executed by stage 03 on the Colab-pinned kernel; stage 04 then checks that every notebook ran cleanly and is fresh.
  The builder is the Macro 102 one made book-agnostic: the address of the book's repository comes from `book.yml` through tokens, and the chapter number comes from the file name.
  Each executed notebook records the hashes of what it was executed from, so a changed source, data file, package lock or pipeline script makes it stale, while an edited data README or book title does not.
  A two-chapter fixture book under `scripts/tests/fixtures/book/` exercises every rule, and a data stage was left for step 8 because the sample data needs no build.
  Verified: pytest reports 531 passed; on a copy of the fixture book the pipeline ran 5 stages, then none, then 3 after one chapter was edited, and its sentence "The value grew by 50% from 2020 to 2022." is printed by a code cell. The kernel tests skip in CI, where `.venv-nb/` is never built.
- **The merge gate now reads chapters and notebooks (#11, D-0006).**
  Six gates now run in `scripts/checks/run_all.py`.
  They check the house style, refuse numbers typed into prose, match the bibliography with the citations, and hold the committed notebooks to the rules of stage 04.
  For a book that follows a copyrighted textbook, two more require a source note under every figure and search for copied runs of text.
  A shared reader, `scripts/checks/qmd.py`, tells prose from code, math, tables and badges, and tells a citation from a cross-reference.
  The owner moved the rule that lets a prose-only chapter edit merge from a phone to its own issue, because it first needs the pipeline to reuse saved outputs.
  Verified: pytest reports 617 passed, and the checks runner exits 0 with six SKIP lines, since this repository has no chapter yet.
  Run on the Macro 102 sources, the gates report what steps 9 and 10 must rewrite, among them 218 typed numbers in Ch 5 and 345 in Ch 1.
- **A prose fix to a chapter can now merge from a phone (#13, D-0007).**
  When only the prose of a chapter changed, the pipeline keeps the saved outputs of its notebook instead of executing it again.
  The notebook then differs from the committed one in its text and one hash, and the risk gate reads both versions to confirm it.
  Code cells keep their identifiers when a paragraph is added, and a new rule refuses a notebook whose cells differ from what its source builds.
  Verified: pytest reports 645 passed, and the checks runner exits 0.
  On a fixture copy, a prose edit kept every output, an added code cell executed the chapter again, and `--fresh` executed both chapters.
- **The book now has a public site, assembled and checked before it leaves (#15, D-0008).**
  Stage 06 gathers the preface, the AI-use disclosure, the license page and the executed chapters into `build/site/`.
  The site keeps the look of the Macro 102 site, and every book token is filled from `book.yml`.
  Quarto renders that folder without executing any code, and a new CI job does the same with a Quarto whose digest it checks first.
  A publish tool copies the folder into the checkout of the public site repository and remembers what it wrote.
  A fix made there by hand then stops the next publish instead of being overwritten.
  Two security reviews hardened the new code, after which stage 06 writes only into `build/site/` and the publish tool refuses paths into `.git` in any letter case.
  Verified: pytest reports 746 passed, including a Quarto render of the fixture book and a publish into a real `git init` checkout; the checks runner exits 0.
  The disclosure page still holds four `[FILL]` markers for the author.
- **The book now has a hub with an AI layer (#17, D-0009).**
  Stage 06 writes a second public tree, `build/hub/`, a small website with a home page and a For AI page.
  It serves the book as plain files an AI assistant can read.
  They are a map in `llms.txt`, the whole book in `llms-full.txt`, an index in `ai/book.json` and one Markdown file per chapter.
  Each chapter file is read from the executed notebook, so it carries the sentences the code printed, numbers included, and leaves the figures to the web page.
  The site gained a For AI link to the hub, and the publish tool copies the hub as it copies the site.
  Verified: pytest reports 787 passed, including a render that finds every section anchor of the index in the rendered chapter pages; the checks runner exits 0.
- **The sample chapters have their data (#19, D-0010).**
  The fifteen data files of Chapter 1 and the four that Chapter 5 reads were copied from the macro102 site, byte for byte, at one recorded commit.
  Each folder keeps the macro102 notes on sources, columns and known quirks as its README, with a note on where the files came from.
  A new gate refuses a chapter data folder without notes, or a file its notes do not name.
  Verified: `cmp` found all nineteen files identical to the source; pytest reports 795 passed; the checks runner exits 0.

## 2026-12-22

- **Chapter 1 is the first sample chapter of the book (#21, D-0011, D-0012).**
  It is Chapter 1 of the original book, copied word for word and then made a chapter of the Sample Book, with a note under the title that names its source and license.
  A style pass brought it to the house rules, and a numbers pass took every typed number out of its prose.
  Each number from the data is now printed by a code cell, which also checks the claims around it, and the values a worked example assumes sit in its equations.
  That check caught one claim of the original that the data cannot fully support, about the depth of the last two recessions, and the text now says how far the data reach.
  The solutions of the practice problems moved into a collapsed box at the end of the chapter, where their code runs on the data instead of standing beside typed results.
  Verified: the gates report 0 hard style violations and 0 typed numbers, pytest reports 799 passed, and the checks runner exits 0 with the notebook gate reading a real chapter.
  The pipeline executed the chapter and validated it as clean and fresh, a second run found every stage up to date, and Quarto rendered the site with no warning.
  Two things still need an eye: the quotes from the textbook were carried from the original chapter and not checked against the book, and a few sentences read differently because a number now comes from code.
- **The secret scanner mistook a hash for a key, and the cause is fixed (#21, D-0013).**
  The first committed notebook carried a record entry named `tokens`, holding a hash of the public addresses in `book.yml`, and gitleaks read it as a leaked key.
  The entry is now named `values`, a test keeps every name of the record clear of the words the scanner looks for, and the chapter was executed again.
  The one finding already in history is listed in `.gitleaksignore` by its exact fingerprint, so the scanner still reads everything else.
  Verified: pytest reports 800 passed and the checks runner exits 0; the gitleaks job of the pull request is the check of the ignore line.
- **The style gate counted a full stop after "step" as an abbreviation, and now it does not (#24).**
  The gate hides the full stop of abbreviations such as "p." (page) before it counts sentences, but it also matched the end of longer words, so "in step." and "that group." ended no sentence.
  A paragraph of three such sentences was reported as two, and a line holding two sentences could pass.
  The sample Chapter 5 found it, and an abbreviation now matches only as a whole word, with a test of both kinds.
  Verified: the new test failed before the fix and passes after it, pytest reports 801 passed, and the gate gives the same totals as before on every page of the book and every guide.
- **Chapter 5 is the second sample chapter of the book (#23, D-0011, D-0012, D-0014).**
  It is Chapter 5 of the original book, on the Solow growth model, copied word for word and then made a chapter of the Sample Book.
  The steps were those of Chapter 1.
  A style pass brought it to the house rules.
  A numbers pass then took the typed numbers out of its prose, from 214 at the start of the pass to none.
  Fig. 8 draws its lines with an option of plotly that needs statsmodels, so the notebook environment added it, as Colab ships it (D-0014).
  Checking the claims of the chapter against the data changed a few of them.
  The investment rate of Korea now reads about 14 and about 42 percent, and Problem 3 gives India a return about 4 percent lower (it said 5).
  Problem 4 names Anguilla and the Turks and Caicos Islands where it named Bermuda.
  Two figures of the practice problems come from outside the data of the chapter, and both were checked at their sources.
  The IMF release gives the investment of China, and the World Bank gives population growth.
  The solutions moved into a collapsed box at the end of the chapter, as in Chapter 1.
  Verified: the gates report 0 hard style violations and 0 typed numbers, pytest reports 801 passed, and the checks runner exits 0.
  The pipeline executed the chapter and validated both chapters as clean and fresh, and Quarto rendered the site with no warning.
  Two things still need an eye.
  The quotes from the textbook were carried from the original chapter and not checked against the book, and the sliders were not moved in Colab.
- **Each sample chapter has a quiz (#27, D-0015).**
  The write-quiz skill of macro102 came over with its engine, its validator, and the question banks and fact-checks of Chapters 1 and 5.
  Each file was first copied byte for byte, so every later change reads as a diff against the original.
  The engine now takes the title, author, license and languages of the book from `book.yml`, and the macro102 apps left its navigation bar.
  A new stage 05 builds one page per bank.
  Stage 06 puts the pages on the site, lists them on the hub, and names them in the files for AI.
  A new token, `quiz_url`, gives a chapter the address of its quiz, and both chapters now show a gold Open Quiz badge.
  A new gate validates every bank, runs every fact-check, and fails a chapter that links a quiz without a bank.
  The fact-checks use numpy, so numpy joined the tooling environment at the Colab version (D-0015).
  The author tools (`code/tools/quizzes.py`) size a quiz, lay out a bank and check it.
  The issue named that file `quiz.py`, which would have shadowed `code/quiz.py`.
  The banks changed only where they named the original book: its title, one reference to another chapter, and the pointers into each chapter.
  Verified: pytest reports 869 passed, the checks runner exits 0, and both fact-checks pass (109 and 103 checks).
  The pipeline built both pages, a second run found every stage up to date, and Quarto rendered the site with no warning.
  The browser test passed 97 of 97 checks on each page, run with Playwright in a scratch environment, and its screenshots were looked at.
  Two things still need an eye: the pages in a browser at phone width, and the choice that a page embeds its whole bank, exam key included.
- **The secret scanner read the name of a storage key as a secret (#27, D-0013).**
  The quiz engine copied verbatim from macro102 named its exam-attempt counter `"macro102.quiz.ch"` in a variable called `ATTEMPT_KEY`, and gitleaks took the string for a key.
  The next commit had already replaced the literal with a prefix read from `book.yml`, so only that one commit holds it.
  Its finding is listed in `.gitleaksignore` by its exact fingerprint, and the gitleaks job of PR #28 is the check.
- **Each sample chapter has a lecture deck (#29, D-0016).**
  The write-slides skill of macro102 came over with the decks of Chapters 1 and 5, their two mind maps, the shared theme and partials, and four browser checks.
  Each file was first copied byte for byte, so every later change reads as a diff against the original.
  `code/slides.py` takes the live figures of a deck from the notebooks of this book, and stage 05 now renders every deck with Quarto.
  Stage 06 puts the decks on the site, lists them on the hub, and names them in the files for AI.
  A new token, `slides_url`, gives a chapter the address of its deck, and both chapters now show a purple Open Lecture Slides badge.
  A new gate refuses a deck that would not build, holds code, or shows a number its notebook does not hold.
  It found 14 such numbers in the two decks, and each was checked against the notebook or its figures, then corrected or reworded.
  A review of the numbers it passed found one more wrong one: the deck put the investment rate of Korea in the 1950s at 13 percent.
  The sample prints 14, and the gate had passed 13 only because the notebook prints it elsewhere.
  The decks now name this book through tokens, credit the original deck, and link the chapters of the original book that this sample lacks.
  A write-slides skill tells an author how to write, check and link the deck of a chapter.
  Verified: pytest passes, the checks runner exits 0, the pipeline renders both decks, and a second run finds every stage up to date.
  The browser checks passed on both decks (26 of 26 smoke checks, math on every slide, 19 live plots that answer), and the screenshots were looked at.
  Two things still need an eye: the decks presented in a room, and the numbers of the decks that a printed output holds, which were not each read in context.
- **Each sample chapter has a Data Apps page and a Model Apps page (#31, D-0017).**
  The write-data-apps and write-model-apps skills of macro102 came over with the four configurations of Chapters 1 and 5.
  Each file was first copied byte for byte, so every later change reads as a diff against the original.
  `code/apps.py` now does the work of both builders, and stage 05 builds and renders every page with Quarto, in the format of the site.
  Stage 06 puts the pages on the site, lists them on the hub, and names them in the files for AI.
  Two new tokens give a chapter the addresses of its pages, and both chapters now show a teal Data Apps badge and an orange Model Apps badge.
  A new gate refuses a page that would not build or shows a number that neither its notebook nor its chart holds.
  It shares its number trace with the slides gate.
  It found no such number in the sample pages, and each of the 14 numbers it read was checked against its source, as was the math it does not read.
  A style pass rewrote six possessives in the text of the pages.
  A write-apps skill tells an author how to write, check and link the pages of a chapter, and a browser check can be rerun on any page.
  The browser check passed on all four pages at desktop and phone width, with 28 controls that change their charts, and the screenshots were looked at.
  They showed three chapter figures that crowd at phone width, on the chapter pages as well, which is a matter for the chapters.
