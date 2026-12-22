---
name: write-quiz
description: "Write and check the self-assessment quiz of one or more chapters of the book. For each chapter it reads src/chNN-*.qmd, sizes the quiz with a content-unit formula (learning goals + thematic sections + Check-your-understanding boxes + Key results, 20 to 40 questions per set, 1.5 minutes each, pass at 80 percent), writes a Practice set and a separate Exam set of single-answer, select-all and true/false questions with feedback on every option into companions/quizzes/banks/chNN.json, verifies every number and model claim with companions/quizzes/checks/chNN_factcheck.py, runs two adversarial reviewer rounds, builds the page with stage 05, browser-tests it, links it from the chapter with the quiz_url token, and opens a pull request. Use when the user asks to write, rebuild or check the quiz of a chapter, for example /write-quiz 5, 3-7 or all, optionally with --force."
argument-hint: "<chapters: 5 | 3-7 | 2,4,7-9 | all> [--force]"
---

# write-quiz

For each selected chapter, this skill writes a quiz that a reader takes in any browser, with no server and no AI.
The reader enters a name and chooses Practice, with feedback on every option after each answer, or Exam, with feedback only after submitting.
The full key and a printable certificate come only at 80 percent or more, and below that the reader gets a review without the key and a printable report.

The work is split the same way for every chapter.
The tools do the mechanical steps: sizing, the layout of the bank, validation, the cue and leak detectors, the page, and the browser test.
The model does the judgment steps: the blueprint, the items, the fact-check, applying the reviews, and looking at the screenshots.

The rules for items are in [references/authoring_rubric.md](references/authoring_rubric.md).
Follow them exactly, because they were earned on 17 metricsAI quizzes and 21 macro102 quizzes, mostly by a reviewer catching a real defect.
A rule that looks pedantic is usually the trace of a key that a careful student could have guessed.

## Fixed facts

- **Input:** the chapter source `src/chNN-*.qmd`.
  The skill changes only its first line, where the quiz badge goes.
  When `companion_guard.enabled` is true in `book.yml`, the textbook the book follows is never a source: no sentence, example or exercise is copied or closely paraphrased from it.
- **Outputs**, all in this repository:
  - `companions/quizzes/banks/chNN.json`, the question bank, Practice and Exam;
  - `companions/quizzes/checks/chNN_factcheck.py`, the chapter constants, the model as functions, and a check of every number and model claim in the bank (exit 0 when all pass);
  - the badge on the first line of `src/chNN-*.qmd`, and the notebook that stage 03 rebuilds from it (prose only, outputs kept);
  - the page `build/companions/quizzes/chNN.html`, built by stage 05 and never edited by hand; stage 06 puts it on the site as `quizzes/chNN.html`.
- **Scope:** chapters only, since an appendix has no quiz.
- **Python:** `.venv/bin/python`, run from the root of the repository.
  The fact-checks run in the merge gate, so they use the standard library and numpy only.
- **The tools** (`code/tools/quizzes.py`, outside the pipeline):
  - `inspect N` prints the title, the excluded ranges, the sizing, and the type and difficulty mixes;
    it also lists the learning goals, the thematic sections, the boxes with their line ranges, and the Practice problems (`inspect all --table` gives one line per chapter);
  - `format N` writes the house layout and numbers the ids in display order;
  - `check N` prints the problems, the type and key balance, the cue warnings, the leak hints, and the result of the fact-check.
- **The engine** is `code/assets/quiz-engine.html`, and `code/quiz.py` validates a bank and fills the engine.
  The engine reads the identity of the book, its license and its languages from `book.yml`.
  An engine bug is fixed in the engine, and then every quiz is rebuilt and tested again.
- **The page in the book:**
  - the chapter links it with the token `{{< book quiz_url >}}`, in a gold `Open | Quiz` badge after the Colab badge;
  - the hub lists every quiz, and `llms.txt` and `ai/book.json` name each quiz page.
- **Decisions this skill keeps** (agreed for macro102 on 2026-11-18, and kept by D-0015):
  - **What is tested:** the concepts of the chapter, its model reasoning (equations, diagrams in words, comparative statics, experiments, the running example) and small model calculations, each checked by the fact-check.
    There are no items on code and no real-data numbers or stylized facts.
  - **Size:** take the numbers of `inspect` as they are.
  - **Two sets:** Practice and Exam, parallel by topic and type.
    Practice may restate or adapt the Check-your-understanding questions of the chapter and Practice problems, while Exam items are new.
  - **Language:** the language of the book.
    When `book.yml` lists languages, the page offers a Google Translate menu for them, and the original stays authoritative.
  - **Running:** no interview.
    An existing bank is kept unless `--force` is given.
  - **Governance:** the work happens on an issue branch and ends in a pull request.
    A human reviews it and merges it; this skill never merges and never publishes.

## Workflow, per chapter

Several chapters run one after another, each through every step below.
For many chapters at once, one authoring agent may write two or three chapters, each in its own scratch folder.
The lead then validates, builds, tests and links every chapter once.

### 0. Pre-flight

1. Read the issue and work on its branch, `issue-<N>-<slug>` (CLAUDE.md, section 7).
2. Parse the selection (`5`, `3-7`, `2,4,7-9`, `all`, `--force`).
3. If `companions/quizzes/banks/chNN.json` exists and `--force` was not given, skip the chapter and report it as kept.
4. Read the three references end to end: [authoring_rubric.md](references/authoring_rubric.md), [bank_schema.md](references/bank_schema.md) and [review_prompt.md](references/review_prompt.md).
   Skim six to eight items of each type in `companions/quizzes/banks/ch05.json` as the quality bar.

### 1. Inspect and size

```bash
.venv/bin/python code/tools/quizzes.py inspect N
```

### 2. Read the chapter and write the fact-check

1. Read the in-scope part of the source in full: the prose, the Key results, and the answers to the Check-your-understanding boxes.
   Read the takeaways of the figures, the Concluding remarks, and the Practice problems with their solutions too.
   Note the terminology, notation and section names of the chapter for the `concept` labels.
2. Copy [assets/factcheck_template.py](assets/factcheck_template.py) to `companions/quizzes/checks/chNN_factcheck.py` and set `CHAPTER`.
   - **Block 0:** the constants of the chapter, each with the Key result or section it comes from.
   - **Block 1:** the Key-result equations as small functions, with the exact values printed.
   - **Blocks 2 and 3 (CHECKS, CLAIMS):** fill them as the items are written.
3. Run it to get the facts sheet.
   Never trust a number the chapter prints without recomputing it, and record any chapter sentence the model contradicts.

### 3. Blueprint, before any item

| # | Topic (section, Key result, learning goal) | Practice items | Exam items | Types | Difficulty |
|---|---|---|---|---|---|

- The totals equal `n_items` per set, the type counts equal `type_mix`, and the difficulty is close to `difficulty_mix`.
- Every learning goal is assessed at least once per set, except one about writing code, and the order follows the chapter.
- Practice and Exam are parallel by topic and type.
- Plan the key positions up front:
  - single-answer keys balanced over A to D, but not cycled in blocks, with no run of three;
  - true and false split about evenly;
  - select-all keys with varied patterns and numbers of correct options.

### 4. Write the bank

Write `companions/quizzes/banks/chNN.json` per the schema and the rubric.

- **Meta:** `chapter` "NN", `chapter_title` (from `inspect`), `book_title` (the `title` of `book.yml`), `minutes`, `pass_pct` 80 and `n_items`, then `practice` and `exam`.
- **Every item:** a neutral `concept` label with its section reference, the stem, the options in their planned order, feedback for every option, and a Key-idea `explanation`.
  Exam feedback on a wrong option never leaks the key.
- **As you write:** add a CHECKS line for every number in the bank, the arithmetic of each distractor included, and a CLAIMS line for every model claim.
- **Then** lay out the file and number the ids: `.venv/bin/python code/tools/quizzes.py format N`.

### 5. Validate

```bash
.venv/bin/python code/tools/quizzes.py check N
```

- It must report no problem and a passing fact-check.
- Resolve every `WARN`, or justify it as a deliberate exception.
- Read every `HINT` and fix it, or note why it is a false positive.
  A strict collision hint ("key number N is printed in Exx") matters whenever the number could cue the key.
- Every number the fact-check lists as quoted in the bank must trace to a check, or be self-evident (an item count, an equation number, an exponent in a formula).

### 6. Adversarial review, round 1

Spawn one `general-purpose` subagent with the Round 1 prompt of [references/review_prompt.md](references/review_prompt.md), with its placeholders filled.
When it reports:

1. Verify every number and model claim it makes before acting on it, adding CLAIMS checks as needed.
2. Apply every MUST FIX.
   Apply each SHOULD FIX unless it conflicts with the decisions above, and apply a NICE TO HAVE when it is cheap.
   Keep a list of what changed, what was declined and why, and which items became risky.
3. Run `format N`, then step 5 again.

### 7. Adversarial review, round 2

Continue the same reviewer with `SendMessage` and the Round 2 prompt.
Verify, apply, format, and run step 5 again.
Both rounds always run, even when round 1 finds nothing.

### 8. Build and browser-test

```bash
.venv/bin/python code/run_all.py
<scratch>/pw/bin/python -I code/tools/quiz_browser_test.py N --out <scratch>/quiz_tests/chNN
```

- Stage 05 refuses to build any page while one bank has a problem.
- The browser test needs Playwright and Chromium, which never enter `.venv`; its docstring gives the commands for a scratch environment.
- Every check must pass, with no console error.
- Then look at the screenshots: `welcome_dark_1280.png`, `welcome_light_375.png`, `practice_feedback_dark_1280.png`, `fail_review_light_1280.png` (no key in a missed item), `exam_question_dark_375.png`, `certificate_render-1.png`, `report_render-1.png`, and `math_*.png` (formulas typeset, nothing clipped).
- Fix and run again, at most three times, and then report any failure as it is.

### 9. Link, check and open the pull request

1. Add the badge after the Colab badge on the first line of `src/chNN-*.qmd`:
   `[![Open Quiz](https://img.shields.io/badge/Open-Quiz-c9a227?logoColor=white)]({{< book quiz_url >}})`
2. Run `.venv/bin/python code/run_all.py`; stage 03 takes the prose-only path and keeps the outputs.
3. Run the merge gate: `.venv/bin/python -m pytest` and `.venv/bin/python scripts/checks/run_all.py`.
   The quizzes gate validates every bank, runs every fact-check, and fails a badge without a bank.
4. Commit in reviewable steps, each with `Refs #<issue>`: the fact-check and the bank, then the badge with its rebuilt notebook.
5. Append a dated bullet to `LOG.md`.
6. Push the branch and open the pull request with `Closes #<issue>`.
   Its body carries the run record below, because a human reads it there before the merge.

### 10. The run record and the report

The pull request body holds:

- the sizing and the blueprint;
- the type mix and the key balance;
- the result of the fact-check;
- the review findings fixed and declined;
- the result of the browser test;
- each chapter sentence the model contradicts.

Then print:

```text
Quiz written: Chapter N, <chapter title>
   Size: <n> + <n> questions, <m>-minute countdown, pass 80%   (units <u>: lg <g>, sec <s>, cyu <c>, kr <k>)
   Types per set: single <a> / multi <b> / tf <c>   |  keys A<.>B<.>C<.>D<.>  T/F <t>/<f>
   Fact-check: <x>/<x> checks   |  Validator: 0 problems, <w> warnings, <h> hints (all reviewed)
   Review: round 1 <M> must / <S> should fixed; round 2 <M2> / <S2>   (declined: <d>, in the PR)
   Browser test: <p>/<p> passed (screenshots: <scratch>/quiz_tests/chNN/)
   Chapter prose vs. model: <none | short description and the section>
   Pull request: <url>   (the page goes live when a human merges it and the book is published)
```

## Pedagogical contract

The rubric is authoritative, and these five lines summarize it.

1. The quiz measures understanding, not test-wiseness: no position, length, hedge, punctuation, negation-pair or cross-item cues, and the select-all keys vary.
2. Below 80 percent, the key stays hidden, and exam feedback on a wrong option teaches without revealing.
3. Every number and model claim is verified by the fact-check, and rounded from the exact value.
4. Practice teaches and never hands over an exam answer.
5. Half the items ask the reader to use the models of the chapter.

## Reference files

- [references/authoring_rubric.md](references/authoring_rubric.md): the rules for items, cues and leaks.
- [references/bank_schema.md](references/bank_schema.md): the bank, its markup, KaTeX and the house layout.
- [references/review_prompt.md](references/review_prompt.md): the prompts of the two reviewer rounds.
- [assets/factcheck_template.py](assets/factcheck_template.py): the skeleton of a fact-check.
- `code/tools/quizzes.py`: `inspect`, `format` and `check`.
- `code/tools/quiz_browser_test.py`: the end-to-end test in a browser, with screenshots and PDFs.
- `code/quiz.py`: the validator, the cue and leak detectors, and the page builder.
- `code/assets/quiz-engine.html`: the engine.
  Text it renders after the page loads must call `retranslate()`, and anything that must stay in the original language (math, names, the certificate) gets `class="notranslate" translate="no"`.
- `scripts/checks/quizzes.py`: the merge gate of the quizzes.

## Acceptance tests

- `code/tools/quizzes.py inspect all --table` gives 30 items for Chapter 1 and 20 for Chapter 5, as macro102 does.
- A broken bank (a bad `n_items`, `$\beta$`, an unbalanced `\(`, a bare `<`) fails `check` and the merge gate (`scripts/tests/test_quizzes.py`).
- For both sample chapters, `check` reports no problem, the fact-check passes, and the browser test passes.
- A run changes no file outside the bank, the fact-check, the chapter source, its notebook, and `LOG.md`.

## Version

- 1.0 of this template, ported on 2026-12-22 from write-quiz 2.1 of macro102 (commit 38fffa2), which was adapted on 2026-11-18 from the metricsAI skill (1.0, 2026-10-15).
- The pilot chapter was Chapter 5, The Solow Growth Model.
