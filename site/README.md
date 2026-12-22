# site/: the skeleton of the public site

This folder holds the parts of the public site that are the same in every book.
Stage 06 (`code/06_assemble.py`) copies it into `build/site/`, together with the pages in `src/`, the executed notebooks and the chapter data.
It adds the companions that stage 05 builds, such as the quiz pages, the lecture decks and the app pages.
Nothing here is specific to one book, so a new book changes `book.yml` and the colors in the two theme files, and nothing else.

| File | What it does |
|---|---|
| `_includes/plotly-head.html` | Loads plotly.js, pinned to the version and the hash of the notebook environment. |
| `_includes/plotly-theme.html` | Recolors the saved charts in dark mode, live, from one light copy. |
| `_includes/plotly-controls.html` | Draws chart menus and sliders as page controls, so they work on a phone. |
| `_includes/book-layout.html` | The cover, the link buttons, the phone table of contents and the sidebar toggles. |
| `_includes/styles.css` | The layout and the components, in the `--book-*` color roles. |
| `_includes/theme-dark.scss`, `theme-light.scss` | The two palettes; a new book sets its colors here. |
| `_includes/highlight-dark.theme` | Code colors in dark mode. |

What differs from book to book reaches the browser through one generated file.
Stage 06 writes `_includes/book-data.html`, which sets `window.BOOK` (the title, the cover, the link buttons) from `book.yml`.
Edit `book.yml` to change it, never the generated copy in `build/`.

The includes are ported from the macro102 site and stripped of what only that book needed.
Two of its parts arrive in later steps of issue #1: the podcast player (step 14) and the translated home pages (step 15).
The country highlight of the macro102 charts and its Google Translate widget are not ported.

The hub of the book (`hub/`) has the look of the site.
Stage 06 copies four of these files into it: the two themes, the code colors and `styles.css`.
A color set here therefore reaches both public repositories, and it is set once.
