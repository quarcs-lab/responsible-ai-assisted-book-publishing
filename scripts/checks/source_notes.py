"""Gate (copyright guard): every figure is followed by a note that credits the source.

Usage:  python scripts/checks/source_notes.py [--root DIR]

It runs only when `companion_guard.enabled` is true in book.yml, for a book
that follows an existing, copyrighted textbook. Otherwise it prints SKIP.

A figure is a run of code cells in a committed notebook in which a cell shows
a chart (a Plotly figure or an image) or is a widget or website cell. The first
markdown cell after the run must be its source note:

  S1  the note exists and starts with **Source
  S2  the note names the textbook (`companion_guard.source`)
  S3  the note links to it (`companion_guard.source_url`)

The note is where an adapted figure says what it was adapted from, so a reader
and a rights holder can both see it. Wording such as "Adapted from Fig. 5.2 of
..." or "Inspired by ..." is the author's to choose; this gate checks only that
the credit is there.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code"))
FIGURE_DATA = ("application/vnd.plotly.v1+json", "image/png", "image/svg+xml", "image/jpeg")
USAGE = "usage: python scripts/checks/source_notes.py [--root DIR]"


def is_figure(cell) -> bool:
    if cell.cell_type != "code":
        return False
    if {"widget", "website"} & set(cell.metadata.get("tags", [])):
        return True
    return any(key in out.get("data", {}) for out in cell.get("outputs", []) for key in FIGURE_DATA)


def notes(nb, source: str, url: str) -> list[tuple[str, str]]:
    """(cell id of the figure, problem) for every figure without a proper note."""
    problems = []
    cells = nb.cells
    i = 0
    while i < len(cells):
        if cells[i].cell_type != "code":
            i += 1
            continue
        start = i
        while i < len(cells) and cells[i].cell_type == "code":
            i += 1
        run = cells[start:i]
        if not any(is_figure(c) for c in run):
            continue
        where = next(c for c in run if is_figure(c)).get("id", f"#{start}")
        note = cells[i].source.lstrip() if i < len(cells) else ""
        if not note.startswith("**Source"):
            problems.append((where, "S1 no source note follows the figure"))
            continue
        if source.lower() not in note.lower():
            problems.append((where, f"S2 the source note does not name {source}"))
        if url and url not in note:
            problems.append((where, f"S3 the source note does not link to {url}"))
    return problems


def main(argv: list[str]) -> int:
    root = ROOT
    if argv[:1] == ["--root"] and len(argv) == 2:
        root = Path(argv[1]).resolve()
    elif argv:
        print(USAGE, file=sys.stderr)
        return 2
    import nbformat
    from book import BookError, load
    try:
        book = load(root / "book.yml", root)
    except BookError as exc:
        print(f"source notes: book.yml does not load:\n{exc}")
        return 1
    if not book.guard.enabled:
        print("SKIP source notes (companion_guard is off in book.yml)")
        return 0
    errors = checked = 0
    for slug in book.slugs():
        path = root / "notebooks" / f"{slug}.ipynb"
        if not path.exists():
            continue                 # the notebook gate reports a missing notebook
        checked += 1
        nb = nbformat.read(path, as_version=4)
        for where, problem in notes(nb, book.guard.source, book.guard.source_url):
            print(f"notebooks/{slug}.ipynb: cell {where}: {problem}")
            errors += 1
    print(f"source notes: {checked} notebook(s), {errors} problem(s).")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
