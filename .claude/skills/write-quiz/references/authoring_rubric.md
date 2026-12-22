# Authoring rubric: the chapter quizzes of the book

Read this file end-to-end before writing a single item. The rules were earned on the author's metricsAI
book (17 chapter quizzes, each with two adversarial reviews), where most of them caught a real defect;
macro102 (*Data Science and Macroeconomic Models*) restated them for intermediate macroeconomics, and
this template keeps them for a book of any subject. The examples come from the two sample chapters,
which are macroeconomics: Islandia is their running example, and a book of another subject reads it as
its own running example. Chapter 5 (The Solow Growth Model) was the pilot.

The quiz must measure **understanding of the chapter**, not test-taking skill. A student who has not
learned the concept should not be able to pass by elimination, option length, answer position, feedback
leaks, or cross-references between items.

---

## 1. Scope

- **Source:** the chapter source `src/chNN-*.qmd` only (the book's own text, its running example,
  Key results, Check-your-understanding boxes, figures' takeaways, Practice problems). When the book
  follows a textbook (`companion_guard` in `book.yml`), never that textbook: no sentence, example or
  exercise is copied or closely paraphrased from it.
- **In scope:** Learning goals, the Model overview (the running example, the tagged equations, Key-result boxes,
  "In words", CYU boxes, Recap), the prose of the thematic `##` sections (what each figure shows and
  what the model predicts), Concluding remarks, and the conceptual and modeling Practice problems.
- **Out of scope:**
  - `## Model in code` and every code cell, "Your turn" coding tasks, Python syntax, pandas or Plotly
    (no code-reading items);
  - real-data numbers and stylized facts ("Korea invested 35% of GDP", "U.S. growth averaged 2%"), even
    when the chapter quotes them. A data section is quizzed through its *concept* (e.g. the principle of
    transition dynamics, how to read a ratio scale), never through its values;
  - anything not taught in this chapter (later chapters may reuse earlier ideas, but every item must be
    answerable from this chapter's text).
- **Model calculations are in scope:** small computations with the chapter's equations (a steady state,
  a growth rate, an elasticity, a one-period update), with the values of the chapter's running example
  or a "Suppose" scenario. Every number is verified by the fact-check (§6).

## 2. Blueprint

- **Size:** from `code/tools/quizzes.py inspect` (`sizing.n_items`, `sizing.minutes`). Practice and Exam both have
  exactly `n_items` items. Pass mark is always 80%.
- **Topics:** allocate items in proportion to the chapter's thematic sections, Key results and learning
  goals. Every learning goal except the Python one ("write short Python functions…") is assessed at least
  once per set. Order items to follow the chapter's flow (the quiz shows them in fixed order).
- **Parallel sets:** Practice mirrors the Exam topic by topic, item type by item type, but never with the
  same scenario and the same answer (see §7).
- **Type mix** (`type_mix`): ~63% `single` (4 options), ~17% `multi` (4–5 options, all-or-nothing),
  ~20% `tf`.
- **Difficulty** (`difficulty_mix`): ~15% recall (definitions, notation), ~35% understanding (explain,
  distinguish, read a diagram in words), ~50% application (compute with the model, predict an
  experiment's effect, transfer to a new scenario, spot a fallacy).
- **Grounding (a decision of macro102, 2026-11-18, kept here):**
  - **Practice** may restate or adapt the chapter's "Check your understanding" questions (with its own
    options and feedback) and its conceptual and modeling Practice problems, plus parallel "Suppose …"
    scenarios. Practice teaches.
  - **Exam** items are new: built on the chapter's Key results and the examples of its running example, or on fresh
    "Suppose …" scenarios. The Exam never restates a CYU question, a Practice problem, or a Practice item.

## 3. Stems

- One clear question. Quote the numbers and equations needed; never require a figure or table
  (the quiz is text + math only). Describe a diagram in words when needed ("the investment curve
  \(\bar s y\) and the depreciation line \(\bar d k\) cross at …").
- Use "Suppose …" for hypothetical scenarios; never present invented numbers as real data.
- Scenarios of the running example use the chapter's own parameter values (quote them in the stem).
- For `tf`, the stem is a single declarative statement that is unambiguously true or false as worded.
  Avoid statements that are "trivially false" by an absolute nobody believes; prefer a tempting
  misconception (e.g., "a higher investment rate raises the long-run growth rate of output per person").
- `multi` stems end with "(Select all that apply.)"; `single` stems ask for the *best* answer only when
  several options are partially right by design.

## 4. Options

- Exactly one correct option for `single`; 2+ correct for `multi`; `tf` options are exactly
  `["True", "False"]`.
- Every distractor is a **real misconception** a student could hold after reading the chapter (level vs.
  growth rate, stock vs. flow, movement along a curve vs. shift of the curve, short run vs. long run,
  temporary vs. permanent effect, nominal vs. real, percent vs. percentage points, reversed causality,
  forgetting an exponent or a parameter, using the wrong curve…), not a joke option.
- **Every option is wrong or right for a reason the chapter teaches.** A distractor must not be
  defensible: check it against the model (§6) and against strong-student readings (e.g., "output grows
  faster" is true during the transition but false in the new steady state; say which).
- **No logical-negation pairs** (option B = "not option E"): feedback on one gives away the other. The
  same applies to two-way splits with no third choice ("rises" vs. "falls" with no "unchanged" or
  "first rises, then returns"): add a third, independent alternative.
- **Numeric distractors trace to a named misconception** (forgot the exponent, used \(\bar s\) instead
  of \(\bar s/\bar d\), added instead of multiplying growth factors, used percentage points as percent,
  stopped at k* instead of y*…). No number that no plausible error produces.
- **No complement of the key** (40% when the key is 60%) and **no second option with the key's number**
  unless the item is fully crossed (two values × two interpretations); otherwise wrong-option feedback on
  the twin gives the key away.
- **Strengthening a stem can kill a distractor:** adding "permanently" made "only temporarily" a free
  elimination. Re-read every option after editing a stem.
- **Exact-vs-approximate items need a near distractor** (the exact value next to the elasticity
  approximation), not only far-off scaling errors.
- **No distractor may contradict the item's own stem** ("the economy is below its steady state" when the
  stem says it starts at k*). Such options are free eliminations.

## 5. Cue control (the validator warns on most of these — fix, don't ignore)

- **Key positions:** single-answer keys spread evenly across A–D; T/F answers split ~50/50; multi keys
  vary in pattern (never all odd/even positions, never always "A, C") and in the number of correct options.
- **Multi option counts:** vary the number of *wrong* options too. If every 4-option item has 2 keys and
  every 5-option item has 3, the option count tells students how many boxes to tick.
- **Key sequence:** do **not** rotate keys through A–D in blocks (every run of four a permutation of
  A–D lets students rule out the previous letter). About 1 in 4 consecutive single items should share a
  key letter, with no run of 3+. Plan the sequence, then check with the validator.
- **Hedges in T/F:** if every True statement is hedged ("about", "tends to") and every False one is
  absolute ("always", "never"), the wording predicts the answer. Mix them, and plan T/F flips together:
  flipping one item to fix a cue can force a second flip to keep the split.
- **Length, both ways:** aim for the key being the longest option in roughly 20–40% of wordy items.
  Padding distractors until the key is *never* longest is a cue too ("avoid the longest" works). In
  multis, the correct options must not all be longer than the wrong ones, and 4-option multis must not
  all have exactly 2 keys.
- **Hedges and absolutes:** don't put "about / tends / may" only on the key and "always / exactly /
  never / guarantees / only" only on distractors.
- **Grammar and punctuation:** all options in an item share sentence form and end punctuation.
- **Echo:** the key must not repeat the stem's wording while distractors don't.
- **Concept labels** (`concept`, shown to failing students) are neutral topic names with a section
  reference, never the answer and never the property under test. Good: "The steady state (Model
  overview, Key result: the steady state)". Bad: "Investment cannot sustain growth (Section …)".
- **Validator HINT lines** (`code/tools/quizzes.py check`, "leak hints") flag likely one-step-correction feedback, a
  computed key value printed in another exam item, and practice keys worded like exam keys. They are
  heuristics: read every one, fix it or note why it is a false positive.

## 6. Numbers and model claims

- Every number comes from the chapter's **facts sheet** (`checks/chNN_factcheck.py`) and is rounded
  **from the exact value** in the precision the item shows.
- When an item uses a rounded value the chapter prints (e.g., "k* ≈ 2.83"), compute the options from
  that rounded value and check them in the facts sheet; a product of rounded shown factors must equal
  the shown result, or show the factor symbolically.
- **Every qualitative model claim** an item relies on (sign of a comparative static, "converges",
  "grows faster when further below the steady state", "unchanged in the long run") is asserted in the
  fact-check's CLAIMS block, numerically (finite differences, a simulation of the law of motion, sympy).
  Chapter prose is *not* evidence: chapter text can be loose ("investment raises growth" holds only
  during the transition).
- **Elasticities and growth approximations** are approximate: phrase what-if values as "about" or
  "closest to", and check that the exact value is nearest to the key, not to a distractor.
- **Percent vs. percentage points:** say which; check both readings against the options.
- **Hypothetical scenarios must be internally consistent:** parameters in their admissible ranges
  (0 < s < 1, d > 0, shares that add up), and a "Suppose" economy that the chapter's model can describe.
- **Coincidental collisions leak too:** a key value that equals another exam item's printed number is a
  leak even if the meanings differ; rescale the scenario.
- **A key that contradicts chapter prose** (even when the model backs it) must be checkable from the
  stem; otherwise choose another key and report the prose sentence (its line in the source) as a contradiction.
  Never edit the chapter.
- **Constants the chapter gives** (the parameters of its running example, a Key-result example's values)
  go in the labeled CHAPTER CONSTANTS block, with the title of the Key result or section they come from.

## 7. Independence

- **Within the exam:** no item may answer another. Check that no stem, option, feedback, or explanation
  states a fact another exam item tests (e.g., one item's option stating the steady-state formula while
  another asks students to compute k*). Students navigate freely between exam items.
- **Practice → Exam:** practice may teach the same concept, but never the same scenario with the same
  answer, the same distractor set in the same roles, or explanations that name an exam item's answer.
  Mirror rather than clone (practice uses a *fall* in the investment rate where the exam uses a rise).
- **Computed values leak:** a number an item asks students to compute must not be printed in any other
  exam stem or option. Watch derivable formulas too: printing \(\bar s\), \(\bar d\) and k* in different
  stems lets students recover y*.
- **Options teach rules:** an option or a true T/F statement must not state a rule that another exam
  item tests ("the economy grows faster the further it is below its steady state" answers a transition
  dynamics item).
- **Practice feedback and explanations** must not state an exam item's answer, even in a different
  scenario. The line: practice *may* teach the general rule an exam item applies; it must not contain the
  specific proposition an exam option or T/F statement tests, or reuse an exam item's distractors in the
  same roles.
- **One rule, one exam item:** when several Key results teach the same rule (e.g., the steady state with
  and without population growth), assign it to one exam item in the blueprint and test other angles
  elsewhere.
- **Words imply answers:** "overshoots" implies a dynamic path; "permanently" implies a level effect.
  Read every stem against its neighbors.
- **Stems leak too:** an exam stem that states a fact (e.g., "in the steady state, investment equals
  depreciation") can rule out options in another exam item. Read every exam stem against every other
  exam item.

## 8. Feedback and explanations

Every option has its own `feedback`; every item has an `explanation` ("Key idea").

- **Correct-option feedback:** "Correct. …" plus why.
- **Practice wrong-option feedback:** may teach directly (the key is shown anyway).
- **Exam wrong-option feedback is shown to failing students *without* the key.** It must:
  - explain why *that* choice fails or point to the concept/section to revisit;
  - **never** state the correct value or option, quote the key, give the one-step correction ("you
    forgot the exponent", "you used s instead of s/d"), or negate a sibling option;
  - TF items are exempt (the leak is accepted), but still prefer "revisit Section X";
  - **fully crossed items** (two dimensions × two values): give every wrong option the *same* neutral
    feedback;
  - avoid one-step corrections such as "Check the exponent", "Check which curve shifts", "Check the
    direction of the change", "Check the last step".
  - Good: "Revisit how the steady state is found from the Solow diagram (Model overview, Key result:
    the steady state)." Bad: "You stopped at k*; take the cube root."
- **Explanation (Key idea):** 1–3 sentences, cites the Key result or section, may state the answer and
  the worked computation (shown only with the full key).

## 9. Wording of the subject (macroeconomics, in the sample)

Use the chapter's terminology and notation as the chapter writes them, and keep the distinctions of the
subject sharp. A book of another subject replaces this list with the distinctions its own field keeps.
For macroeconomics:

- **levels vs. growth rates;** a permanent change in a level is not a permanent change in a growth rate;
- **stocks vs. flows** (capital vs. investment and depreciation);
- **steady state** (k and y constant per person, in the chapter's model) vs. **transition dynamics**
  (the path toward it) vs. **balanced growth** (when the chapter has growth in A or population);
- **comparative statics** compare steady states; an **experiment** describes the path from one to the
  other; **elasticities** answer "by about what percent";
- **ratio (log) scale:** equal distances are equal growth rates; a straight line is constant growth;
- **real vs. nominal**, **percent vs. percentage points**, **per person vs. total**;
- short-run chapters: **output gap** \(\tilde Y\), **potential output** \(\bar Y\), and the sign
  conventions of the **IS**, **MP** and **Phillips** curves exactly as the chapter writes them;
- association in data is not causation; a model's prediction is not a fact about the data.

## 10. Style and markup

- US spelling; **serial (Oxford) comma**.
- `$` is **currency only**. Math uses KaTeX delimiters `\( … \)` (inline) and `\[ … \]` (display); in
  JSON, backslashes are doubled: `"\\( k^* = \\left(\\frac{\\bar s \\bar A}{\\bar d}\\right)^{3/2} \\)"`.
  The chapter's `$…$` math must be rewritten with these delimiters.
- Allowed inline HTML: `<b> <i> <sub> <sup> <br> <code>`. A literal less-than sign is `&lt;`.
- Plain Unicode is fine for simple symbols (×, −, ≈, ÷, ∆). Within one item, write a symbol either in
  KaTeX or in Unicode, not both. Bars and tildes (\(\bar s\), \(\tilde Y\)) always in KaTeX.
- Never put `<script` anywhere (the validator rejects it).
