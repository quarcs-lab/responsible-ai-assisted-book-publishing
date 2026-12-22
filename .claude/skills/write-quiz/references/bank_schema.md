# Quiz bank schema: `companions/quizzes/banks/chNN.json`

The bank is the single source of truth for a chapter quiz. Stage 05 (`code/05_companions.py`)
validates it with `code/quiz.py` and inlines it (base64) into the engine `code/assets/quiz-engine.html`
to produce `build/companions/quizzes/chNN.html`, which stage 06 puts on the site as `quizzes/chNN.html`.
Banks live in this private repository; only the built page is published. The page embeds the bank, so
nothing in the bank is secret from a determined reader, but the fact-check and the review stay private
(D-0015). The merge gate (`scripts/checks/quizzes.py`) runs the same validator on every pull request.

## Top level

```json
{
  "meta": {
    "chapter": "05",
    "chapter_title": "The Solow Growth Model",
    "book_title": "Sample Book",
    "minutes": 30,
    "pass_pct": 80,
    "n_items": 20
  },
  "practice": [ /* exactly n_items items, ids P01… */ ],
  "exam":     [ /* exactly n_items items, ids E01… */ ]
}
```

| Field | Rule (enforced by `code/quiz.py`) |
|---|---|
| `chapter` | two digits, equal to the chapter of the file name (shown as "Chapter 5") |
| `chapter_title` | the `.qmd` title without the "N. " prefix (`code/tools/quizzes.py inspect` → `title`) |
| `book_title` | exactly the `title` of `book.yml` |
| `n_items` | from `code/tools/quizzes.py inspect`: multiple of 5 in [20, 40] |
| `minutes` | 1.5 × `n_items`, rounded up to a multiple of 5 |
| `pass_pct` | always `80` |

## Item

```json
{
  "id": "E07",
  "type": "single",
  "concept": "The steady state (Model overview, Key result: the steady state)",
  "stem": "Suppose an economy has \\( \\bar A = 2 \\), \\( \\bar s = 0.25 \\) and \\( \\bar d = 0.1 \\). Which value is closest to its steady-state output per person \\( y^* \\)?",
  "options": [
    {"text": "…", "correct": false, "feedback": "…"},
    {"text": "…", "correct": true,  "feedback": "Correct. …"}
  ],
  "explanation": "Key result: the steady state. …"
}
```

| Field | Rule |
|---|---|
| `id` | `P01`…/`E01`…, sequential in display order, unique (`code/tools/quizzes.py format` renumbers) |
| `type` | `single` (3–5 options, exactly 1 correct; use 4), `multi` (≥3 options, ≥2 correct; use 4–5), `tf` (exactly `["True","False"]`, 1 correct) |
| `concept` | neutral topic + section / Key-result reference; shown to failing students |
| `stem` | question text; trusted inline HTML + KaTeX allowed |
| `options[].feedback` | non-empty for every option (exam wrong-option feedback must not leak the key) |
| `explanation` | "Key idea", shown only with the full key |

Stems must be unique across both sets (normalized). Items display in array order; options display in
array order (no shuffling), so the author controls key positions.

## Markup

- Inline HTML: `<b> <i> <sub> <sup> <br> <code>`. Literal `<` → `&lt;`.
- Math (KaTeX, rendered in the browser): inline `\( … \)`, display `\[ … \]`. The chapter's `$…$`
  must be rewritten. In JSON every backslash is doubled:
  `"stem": "The steady state is \\( k^* = \\left(\\frac{\\bar s \\bar A}{\\bar d}\\right)^{3/2} \\)."`
- `$` is reserved for currency (`$500`); the validator rejects `$` followed by anything but a digit.
  Write "dollars" when no number follows.
- Unicode is fine for light notation: ×, −, ≈, ÷, ∆, ⇒. Bars and tildes go in KaTeX.

## House style for the JSON file

Compact layout (easy diffs and hand edits): one key per line for item fields, one option per line,
two-space indentation, UTF-8, `ensure_ascii=False`. After any programmatic edit (or after inserting or
moving items), normalize the file and renumber ids in display order with:

```bash
.venv/bin/python code/tools/quizzes.py format N
```

## Engine facts the author can rely on

- Practice: answer → "Check" → verdict + every option marked with its feedback + Key idea.
- Exam: free navigation and flags; on submit, below 80% the review shows only the student's picks,
  feedback on their *wrong* picks, "At least one option that also applies was not selected" for
  incomplete multi answers, and the concept label. At 80%+ the full key unlocks and a certificate is
  printable. Retakes are unlimited (attempts counted per browser).
- Countdown = `meta.minutes` in both modes; warnings at 5:00 and 1:00; auto-submit at 0.
- The page follows the book's theme (dark by default; the reader's light/dark choice on the book site
  carries over) and has the book's navigation bar (Chapter N, The book). When `book.yml` turns on
  translations, a Google Translate globe offers those languages (the language of the book is
  authoritative); with none on, there is no globe and Google's script never loads.
- The exam-attempt counter is kept per browser, under a key named after the site repository.
