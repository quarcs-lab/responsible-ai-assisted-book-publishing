"""Turn a chapter source into a notebook, and tidy a notebook after it runs.

Ported from the write-notebook scripts of Macro 102 (build_notebook.py and
nbcommon.py), with everything particular to that book moved to book.yml.

THE SOURCE FORMAT. A chapter source, src/<slug>.qmd, is Markdown with
```{python} code cells:

  - Markdown becomes markdown cells; a line `<!-- cell -->` starts a new one.
  - A code cell may begin with `#| key: value` lines. They are removed from the
    code and kept in the cell metadata, where Quarto reads them.
  - `#| kind:` sets how a cell shows on the website and in Colab:
       widget   a cell with sliders (ipywidgets); its output is cleared after
                execution, because a saved widget is dead in both places
       website  the Plotly-only stand-in for a widget cell; the website shows
                it, with its code folded
       helper   support code; folded on the website and in Colab
       folded   a cell inside a folded box; folded in Colab only
       drawing  the plotting code of a figure; folded on the website and in Colab
    Every kind except widget is a Colab form, so its code must start with a
    `# @title ...` line, which Colab shows in place of the code.
  - A `### ` heading followed by a box `::: {.callout-note .book-fold ...}` is
    saved collapsed in Colab.
  - The `## ` and `### ` headings are numbered here (5.1, 5.1.1, A.1); the
    source stays unnumbered. "Learning goals" and "Practice problems" are not
    numbered, nor are headings that start `Fig. k:` or `Key numbers:`.
  - The first `# ` heading is the chapter title. Without a number it gets
    `5. ` (or `A. `); with one, the number must be the chapter's own.
  - Optional YAML front matter between `---` lines is ignored.
"""
from __future__ import annotations

import json
import re

import nbformat

FENCE = re.compile(r"^```\{python\}[ \t]*\n(.*?)^```[ \t]*$", re.S | re.M)
CELL_BREAK = re.compile(r"^<!-- cell -->[ \t]*$", re.M)
KINDS = {
    "widget": {"output": False},
    "website": {"code-fold": True, "code-summary": "Show the code of the website version"},
    "helper": {"code-fold": True, "code-summary": "Show the helper code"},
    "folded": {},
    "drawing": {"code-fold": True, "code-summary": "Show the drawing code"},
}
FORMS = ("website", "helper", "folded", "drawing")
FOLD_BOX = re.compile(r"^::: \{\.callout-note \.book-fold[ }]")
NUMBER = re.compile(r"^(?:\d+|[A-Z])(?:\.\d+)+ +")
UNNUMBERED = ("Learning goals", "Practice problems")
UNNUMBERED_PREFIX = re.compile(r"(?:Fig\. \d+|Key numbers):")
TITLE = re.compile(r"^# (?:((?:\d+|[A-Z]))\. )?(.+)$")

# Plotly's colab renderer puts MathJax 2.7.5 in every figure. Loaded before the
# MathJax 3 of a Quarto site, it breaks the typesetting of the whole page, and
# no figure needs it, so it is removed from the saved outputs.
PLOTLY_MATHJAX = re.compile(
    r'<script src="https://cdnjs\.cloudflare\.com/ajax/libs/mathjax/2\.7\.5/MathJax\.js\?config=TeX-AMS-MML_SVG">'
    r'</script><script type="text/javascript">if \(window\.MathJax && window\.MathJax\.Hub && '
    r'window\.MathJax\.Hub\.Config\) \{window\.MathJax\.Hub\.Config\(\{SVG: \{font: "STIX-Web"\}\}\);\}</script>')


class BuildError(ValueError):
    """The source breaks a rule of the format above."""


def _value(v: str):
    v = v.strip()
    if v in ("true", "false"):
        return v == "true"
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    return v.strip("\"'")


def code_cell(body: str, i: int):
    lines = body.rstrip("\n").split("\n")
    meta, k = {}, 0
    while k < len(lines) and lines[k].startswith("#|"):
        key, _, v = lines[k][2:].partition(":")
        meta[key.strip()] = _value(v)
        k += 1
    src = "\n".join(lines[k:]).strip("\n")
    kind = meta.pop("kind", None)
    if kind and kind not in KINDS:
        raise BuildError(f"code cell {i + 1}: unknown '#| kind: {kind}' (kinds: {', '.join(KINDS)})")
    cell = nbformat.v4.new_code_cell(src)
    cell.id = f"c{i:03d}"
    if kind:
        meta = {**KINDS[kind], **meta}
        cell.metadata["tags"] = [kind]
        if kind in FORMS:
            cell.metadata["cellView"] = "form"   # Colab: show the title, hide the code
            if not src.startswith("# @title"):
                raise BuildError(f"code cell {i + 1} ({kind}) must start with a '# @title ...' line")
    cell.metadata.update(meta)
    return cell


def markdown_cells(text: str, start: int) -> list:
    cells = []
    for part in CELL_BREAK.split(text):
        part = part.strip("\n")
        if part.strip():
            cell = nbformat.v4.new_markdown_cell(part)
            cell.id = f"m{start + len(cells):03d}"
            cells.append(cell)
    return cells


def strip_number(title: str) -> str:
    return NUMBER.sub("", title)


def number_headings(cells: list, label: str) -> None:
    """Write 5.1 / 5.1.1 into the `## ` and `### ` headings, in place; idempotent."""
    sec = sub = 0
    skip_subs = False
    for cell in cells:
        if cell.cell_type != "markdown":
            continue
        lines, fence = cell.source.split("\n"), False
        for i, line in enumerate(lines):
            if line.startswith("```"):
                fence = not fence
            m = None if fence else re.match(r"(#{2,3}) (.*)$", line)
            if not m:
                continue
            level, title = m.group(1), strip_number(m.group(2))
            if level == "##":
                skip_subs = title in UNNUMBERED
                if skip_subs:
                    num = ""
                else:
                    sec, sub = sec + 1, 0
                    num = f"{label}.{sec} "
            elif skip_subs or sec == 0 or UNNUMBERED_PREFIX.match(title):
                num = ""
            else:
                sub += 1
                num = f"{label}.{sec}.{sub} "
            lines[i] = f"{level} {num}{title}"
        cell.source = "\n".join(lines)


def number_title(cells: list, label: str) -> None:
    """Give the first `# ` heading its chapter number, or check the one it has."""
    for cell in cells:
        if cell.cell_type != "markdown":
            continue
        lines = cell.source.split("\n")
        for i, line in enumerate(lines):
            m = TITLE.match(line)
            if m:
                if m.group(1) and m.group(1) != label:
                    raise BuildError(f"the title says chapter {m.group(1)}, "
                                     f"but the file is chapter {label}")
                lines[i] = f"# {label}. {m.group(2)}"
                cell.source = "\n".join(lines)
                return
    raise BuildError("the source has no '# ' title line")


def build(text: str, label: str, slug: str):
    """The notebook of a chapter source whose tokens are already filled."""
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end < 0:
            raise BuildError("the front matter opened with '---' is never closed")
        text = text[end + 4:]
    # Code and markdown cells are counted apart, so that a new paragraph or
    # cell break never renumbers the code cells: stage 03 reuses the outputs
    # of unchanged code cells, and the risk gate compares them by id.
    cells, pos = [], 0

    def n(kind: str) -> int:
        return sum(c.cell_type == kind for c in cells)

    for m in FENCE.finditer(text):
        cells += markdown_cells(text[pos:m.start()], n("markdown"))
        cells.append(code_cell(m.group(1), n("code")))
        pos = m.end()
    cells += markdown_cells(text[pos:], n("markdown"))
    if "```{python}" in "".join(c.source for c in cells if c.cell_type == "markdown"):
        raise BuildError("a ```{python} fence is never closed")
    number_title(cells, label)
    number_headings(cells, label)
    collapsed = []
    for head, nxt in zip(cells, cells[1:]):
        if head.cell_type == "markdown" and head.source.startswith("### ") \
                and nxt.cell_type == "markdown" and FOLD_BOX.match(nxt.source):
            head.metadata["id"] = head.id   # Colab names cells by metadata.id
            collapsed.append(head.id)
    nb = nbformat.v4.new_notebook()
    nb.cells = cells
    nb.metadata = {
        "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
        "language_info": {"name": "python"},
        "colab": {"provenance": [], "toc_visible": True,
                  **({"collapsed_sections": collapsed} if collapsed else {})},
        "book": {"slug": slug},
    }
    nbformat.validate(nb)
    return nb


def cell_key(cell) -> str:
    """What a cell holds apart from its outputs: its kind, id, text, options and
    anything else it carries, such as attachments.

    Two code cells with the same key produce the same outputs from the same
    data, lock and pipeline code, which is what lets stage 03 reuse them.
    `execution` is left out because nbclient adds it and finish() removes it.
    """
    rest = {k: v for k, v in cell.items() if k not in ("outputs", "execution_count", "metadata")}
    meta = {k: v for k, v in cell.get("metadata", {}).items() if k != "execution"}
    return json.dumps([rest, meta], sort_keys=True)


def differences(built, nb) -> list[str]:
    """How a committed notebook departs from the notebook its source builds to, outputs aside."""
    if len(built.cells) != len(nb.cells):
        return [f"it holds {len(nb.cells)} cells, and its source builds {len(built.cells)}"]
    found = [f"cell {k + 1} ({have.get('id')}) is not what its source builds"
             for k, (want, have) in enumerate(zip(built.cells, nb.cells))
             if cell_key(want) != cell_key(have)]
    if built.metadata.get("colab") != nb.metadata.get("colab"):
        found.append("its Colab settings are not what its source builds")
    return found


def strip_plotly_mathjax(nb) -> int:
    n = 0
    for cell in nb.cells:
        for out in cell.get("outputs", []):
            data = out.get("data", {})
            html = data.get("text/html")
            if html is None:
                continue
            text = "".join(html) if isinstance(html, list) else html
            text, k = PLOTLY_MATHJAX.subn("", text)
            if k:
                data["text/html"] = text
                n += k
    return n


def finish(nb) -> int:
    """Tidy an executed notebook in place; return how many widget outputs were cleared."""
    cleared = 0
    for cell in nb.cells:
        if cell.cell_type != "code":
            continue
        cell.metadata.pop("execution", None)
        if "widget" in cell.metadata.get("tags", []):
            cell.outputs = []
            cleared += 1
    nb.metadata.pop("widgets", None)
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    strip_plotly_mathjax(nb)
    return cleared
