"""Where an executed notebook holds a number: the trace shared by the gates of the companions.

A companion page (a lecture deck, an app page) shows numbers its chapter computed, so each
must appear in the executed notebook of that chapter. Two gates read their text with this
module: scripts/checks/slides.py (issue #29) and scripts/checks/apps.py (issue #31).

  norm(token)             a number as the gates compare it: no thousands separators and no
                          trailing zeros, so 1,408 is 1408 and 0.20 is 0.2
  line_numbers(line)      the numbers a reader sees in a line of Quarto Markdown, read as the
                          numbers gate reads prose (prose_numbers.py): the same allowlist of
                          years, references, equation numbers, names with digits and
                          enumerators, with math, links and HTML unread, plus a number in a
                          code span
  notebook_numbers(nb)    every number a notebook holds, with the most telling place it holds
                          it: a printed output, the text of a figure, the prose of a cell or
                          its code; never the plotted data
  figure_data(fig)        every number of a Plotly figure, its data and frames included, and
                          figure_values(nb) the same for each live figure of a notebook
  rounds_to(shown, vals)  a number read off a figure, as a reader sees it on hover: one of the
                          values rounded to the decimals shown

The trace is a floor, not a fact-check: a small number the notebook holds for another reason
passes.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
# code/slides.py (the live figures of a notebook) shares its name with the slides gate of this
# folder, so code/ goes first while it is imported; a gate that imported it already keeps it.
sys.path.insert(0, str(ROOT / "code"))
import slides  # noqa: E402
sys.path.remove(str(ROOT / "code"))
sys.path.insert(0, str(HERE))
import prose_numbers as PN  # noqa: E402

NUMBER = re.compile(r"\d[\d,.]*")
TEXT_OUTPUTS = ("text/plain", "text/markdown", "text/latex")
FIGURE_SKIP = {"bdata", "uid", "template"}     # encoded arrays, random ids and the theme
# A line that names its source by author and year, such as "Hsiang and Jina (2014": its numbers
# are cited rather than computed.
CITED = re.compile(r"\b[A-Z][\w'\u2019.-]*(?:,? (?:and|&) [A-Z][\w'\u2019.-]*| et al\.)?,? "
                   r"\((?:1[6-9]|20)\d{2}[a-z]?[,;)]")


def norm(token: str) -> str:
    """A number as the gate compares it: no thousands separators, no trailing zeros."""
    t = token.rstrip(".,").replace(",", "")
    if "." in t:
        t = t.rstrip("0").rstrip(".")
    return t or "0"


def numbers_in(text: str) -> list[str]:
    return [norm(m.group(0)) for m in NUMBER.finditer(text)]


def line_numbers(line) -> list[str]:
    """The numbers a reader sees in one line of qmd.scan, beyond the allowlist of the numbers gate."""
    head = PN.LEADING_ENUM.sub(" ", line.head)
    words = PN.LEADING_ENUM.sub(" ", line.text) if line.kind == "heading" else line.text
    shown = list(PN.typed_numbers(f"{head} {words}"))
    shown += [m.group(0).strip("` %") for m in PN.CODE_NUMBER.finditer(line.raw)]
    return [norm(n) for n in shown]


def figure_strings(value, key: str = ""):
    """Every string of a Plotly figure: titles, annotations, labels; never its numbers."""
    if key in FIGURE_SKIP:
        return
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from figure_strings(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from figure_strings(v, key)


def figure_data(fig: dict) -> list[float]:
    """Every number of a Plotly figure: the numbers of its data and frames, and the numbers written
    in its text."""
    values: list[float] = []

    def walk(value, key: str = "") -> None:
        if key in FIGURE_SKIP or isinstance(value, bool):
            return
        if isinstance(value, (int, float)):
            values.append(float(value))
        elif isinstance(value, dict):
            for k, v in value.items():
                walk(v, k)
        elif isinstance(value, list):
            for v in value:
                walk(v, key)

    walk(fig.get("data", []))
    walk(fig.get("frames", []))
    for n in numbers_in(" ".join(figure_strings(fig))):
        try:
            values.append(float(n))
        except ValueError:
            continue
    return values


def figure_values(notebook: Path, appendix: bool = False) -> dict[str, list[float]]:
    """figure_data of each live figure of a notebook, by plot id."""
    return {row["id"]: figure_data(row["_fig"]) for row in slides.collect(notebook, appendix=appendix)}


def rounds_to(shown: str, values: list[float]) -> bool:
    """True when a value, rounded to the decimals of the number shown, is that number."""
    places = len(shown.split(".")[1]) if "." in shown else 0
    target = float(shown)
    return any(abs(round(abs(v), places) - target) < 1e-9 for v in values)


# The place a reviewer should look first: what the code printed, then the text of a figure,
# then the prose of a cell, then its code.
RANK = ("(printed)", "(printed table)", "(figure text)", "(text)", "(code)")


def notebook_numbers(notebook: Path) -> dict[str, str]:
    """Every number an executed notebook holds, with the most telling place it holds it: the
    first printed output that shows it, else the first figure, prose or code that does."""
    nb = json.loads(notebook.read_text(encoding="utf-8"))
    text = lambda v: "".join(v) if isinstance(v, list) else (v or "")
    found: dict[str, str] = {}
    rank = lambda where: next(k for k, kind in enumerate(RANK) if where.endswith(kind))

    def add(where: str, words: str) -> None:
        for n in numbers_in(words):
            if n not in found or rank(where) < rank(found[n]):
                found[n] = where

    for i, cell in enumerate(nb["cells"], start=1):
        kind = "code" if cell["cell_type"] == "code" else "text"
        add(f"cell {i} ({kind})", text(cell.get("source")))
        for out in cell.get("outputs", []):
            if "text" in out:
                add(f"cell {i} (printed)", text(out["text"]))
            data = out.get("data", {})
            for mime in TEXT_OUTPUTS:
                if mime in data:
                    add(f"cell {i} (printed)", text(data[mime]))
            html = text(data.get("text/html"))
            figure = slides.parse_plotly_html(html) if html else None
            if figure is not None:
                add(f"cell {i} (figure text)", " ".join(figure_strings(figure)))
            elif html:
                add(f"cell {i} (printed table)", re.sub(r"<[^>]+>", " ", html))
    return found
