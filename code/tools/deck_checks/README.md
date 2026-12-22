# `code/tools/deck_checks/` — the browser checks of a lecture deck

These four scripts check a deck after stage 05 has rendered it into `build/companions/slides/chNN/`.
The author runs them, and CI does not, because they need Node and a browser, which the pinned tooling of the book does not hold.
The merge gate of the decks is `scripts/checks/slides.py`, and these checks come after it.

| Script | What it checks | Run it as |
|---|---|---|
| `smoke-test.js` | the rendered files, without a browser: the structure, the mind map, the notes, the live figures, the act dividers, the Sources slide and no unfilled token | `BASE="$PWD/build/companions/slides/chNN" node code/tools/deck_checks/smoke-test.js` |
| `deck-shots.cjs` | a screenshot of every slide, with page errors, undrawn plots and overflow | `node code/tools/deck_checks/deck-shots.cjs "$PWD/build/companions/slides/chNN/index.html" <scratch>/shots` |
| `math-check.cjs` | that no slide shows raw LaTeX | `node code/tools/deck_checks/math-check.cjs "$PWD/build/companions/slides/chNN/index.html"` |
| `interact-check.cjs` | the hover, every slider and every menu button of every live figure | `node code/tools/deck_checks/interact-check.cjs "$PWD/build/companions/slides/chNN/index.html"` |

The three browser checks find Playwright wherever it is installed: a project install, the npx cache, or the global npm root.
They use the system Chrome when it is there, and the Chromium of Playwright otherwise.
On a machine without either, run `npm install -g playwright` and `npx playwright install chromium` once; neither touches the repository.

A check that passes cannot see a plot that is hard to read, so look at every screenshot.
The checklist of the write-slides skill, `.claude/skills/write-slides/references/verification-checklist.md`, gives the order of the checks and the report.
When a problem comes from a figure, fix it in the restyle of `code/slides.py`, which serves every deck.

The scripts come from the write-slides skill of macro102 at commit 1cc99e8.
The smoke test changed in two ways: it requires the source to stay out of the rendered folder, and it fails on an unfilled `{{< book >}}` token.
The usage lines name the paths of this book.
