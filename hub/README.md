# hub/: the skeleton of the public hub

The hub is the second public repository of a book, beside the site.
It holds what a reader or an AI assistant uses next to the chapters: today the AI layer, and later the companions of each chapter.
Stage 06 (`code/06_assemble.py`) writes it into `build/hub/`, and `code/tools/publish.py hub` copies that folder into the hub checkout named in `book.yml`.

| Source | What it becomes in `build/hub/` |
|---|---|
| `hub/_quarto-format.yml` | The format block of `_quarto.yml`: the themes, the fonts and the page options. |
| `site/_includes/theme-*.scss`, `highlight-dark.theme`, `styles.css` | Copied into `_includes/`, so the hub looks like the site and a book sets its colors once. |
| `src/hub.qmd` | `index.qmd`, the home of the hub, with every book token filled. |
| `src/for-ai.qmd` | `for-ai.qmd`, the page that explains the AI files. |
| the executed notebooks and two pages | `llms.txt`, `llms-full.txt`, `ai/book.json` and `ai/md/`, written by `code/ai_layer.py`. |
| `book.yml` | `_quarto.yml` (title, navigation, addresses), `robots.txt`, the README and the licenses. |

Quarto renders only the two pages.
It copies the AI files into the website as they are, so an assistant reads exactly what the stage wrote.
Edit the sources above, never the copy in `build/`, which the next run of the stage replaces.
