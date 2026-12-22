# Quizzes

Each chapter may have a self-assessment quiz, and this folder holds what the quiz is made of.
The files stay in the private authoring repository, while the public site receives only the page that stage 05 builds from them.
The procedure that writes a quiz is the write-quiz skill, in `.claude/skills/write-quiz/`.

| Path | What it holds |
|---|---|
| `banks/chNN.json` | The question bank of chapter NN: a Practice set and an Exam set, with feedback on every option. |
| `checks/chNN_factcheck.py` | A script that recomputes every number and model claim of that bank, and exits 1 on any failure. |

## How a bank reaches the reader

Stage 05 (`code/05_companions.py`) validates each bank and builds one self-contained page, `quizzes/chNN.html`, from the engine in `code/assets/quiz-engine.html`.
Stage 06 copies the page into the site, and the chapter links it through the token `{{< book quiz_url >}}`.
The merge gate (`scripts/checks/quizzes.py`) validates every bank, runs every fact-check, and checks that each chapter linking a quiz has a bank.

The page carries the whole bank, the exam key included, because the engine checks the answers in the browser without a server.
A reader who decodes the page can therefore read the key, so the quiz is for self-assessment and not for grading.
What stays private is the bank file itself and its fact-check (D-0015).
In this template, which is a public repository, the two sample banks are public too, and so are the pages they came from.

## Credit

The two sample banks and their fact-checks come from the book *Data Science and Macroeconomic Models*, by Carlos Mendez (2026), licensed under CC BY-NC 4.0.
They were written and reviewed there with the same skill.
Only the title of the book, one reference to another chapter, the paths and the pointers into each chapter changed here.
The quiz engine and its validator were first written for the metricsAI book by the same author, and macro102 adapted them before this template did.
