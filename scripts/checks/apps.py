"""Gate: every app page builds, and every number it shows traces to its notebook (issue #31).

Usage:  python scripts/checks/apps.py [--root DIR]
        python scripts/checks/apps.py [--root DIR] --numbers chNN

The app pages of a chapter are its Data Apps page and its Model Apps page. Each is
a configuration, companions/apps/data_apps/chNN.json or model_apps/chNN.json, that
names charts of notebooks/<slug>.ipynb and gives each one a title and a hint, and
on a model page its equations, a "where" line and a takeaway. Stage 05 renders the
page with Quarto (code/apps.py). This gate runs on every pull request, so a page
that would not build, or that shows a number its chapter never computed, never
merges:

  A1  the configuration has no problem that would stop stage 05: its chapter in
      book.yml, valid JSON with the right fields, its executed notebook, one
      chart for each entry and one entry for each chart
  A2  every number in the title, hint, "where" line and takeaway of an entry
      appears in the executed notebook, or is a value of the chart the entry
      names, rounded as the entry writes it
  A3  a chapter that links an app page ({{< book data_apps_url >}} or
      {{< book model_apps_url >}}) has its configuration

A2 reads the text of an entry as the slides gate reads a deck, through the trace
the two share (number_trace.py): the allowlist of the numbers gate, with math,
links and HTML unread, so the equations of an entry are not read. A line that
names its source by author and year is not read either. A chart is what an entry
describes, so a number read off it needs no declaration, unlike a deck: a value
of its data or text, rounded to the decimals the entry writes, passes.

A2 is a floor, not a fact-check: a small number the notebook holds for another
reason passes. --numbers lists every number of the pages of one chapter with the
places that hold it, its own chart first, so a reviewer can check each one in its
context.

A book with no configuration and no chapter that links an app page prints SKIP,
so a run over nothing never reads as a clean result.
"""
from __future__ import annotations

import sys
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
# This gate shares its name with code/apps.py, and the slides gate with code/slides.py, so code/
# goes first on the path, and those modules are imported before the readers of this folder.
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "code"))
import apps  # noqa: E402
import book as B  # noqa: E402
import chapters as CH  # noqa: E402
import slides  # noqa: E402
import number_trace as NT  # noqa: E402
import qmd  # noqa: E402

USAGE = "usage: python scripts/checks/apps.py [--root DIR] [--numbers chNN]"
FIELDS = ("title", "hint", "where", "takeaway")


def entry_numbers(entry: dict) -> list[tuple[str, str, str]]:
    """(field, number, why it is not read or "") for every number an entry shows."""
    out: list[tuple[str, str, str]] = []
    for field in FIELDS:
        text = entry.get(field)
        if not isinstance(text, str):
            continue
        lines, _ = qmd.scan(text)
        for line in lines:
            why = "cited" if NT.CITED.search(line.raw) else ""
            out += [(field, n, why) for n in NT.line_numbers(line)]
    return out


def chart_values(chart) -> list[float]:
    """Every number of the figures a chart cell drew: their data and their text."""
    values: list[float] = []
    for out in chart.get("outputs", []):
        html = out.get("data", {}).get("text/html", "")
        figure = slides.parse_plotly_html("".join(html) if isinstance(html, list) else html)
        values += NT.figure_data(figure) if figure else []
    return values


def off_chart(number: str, values: list[float]) -> bool:
    """True when no value of the chart, rounded as the number is written, is that number."""
    try:
        return not NT.rounds_to(number, values)
    except ValueError:
        return True


def pages(root: Path, book: B.Book, kind: str, path: Path):
    """(notebook, [(chart, entry)]) of a configuration stage 05 would build; None otherwise."""
    if apps.problems(root, book, kind, path):
        return None
    notebook = CH.notebook(root, apps.chapter_slug(book, path.stem))
    nb = nbformat.read(notebook, as_version=4)
    pairs, _ = apps.matched(kind, nb, apps.load(path)["apps"])
    return notebook, [(chart, entry) for _, chart, _, entry in pairs]


def check(root: Path, book: B.Book, kind: str, path: Path) -> list[str]:
    where = path.relative_to(root).as_posix()
    found = apps.problems(root, book, kind, path)
    if found:
        return [f"A1 {where}: {p}" for p in found]
    notebook, pairs = pages(root, book, kind, path)
    held, name, problems = NT.notebook_numbers(notebook), notebook.relative_to(root).as_posix(), []
    for chart, entry in pairs:
        values = None
        for field, number, why in entry_numbers(entry):
            if why or number in held:
                continue
            values = values if values is not None else chart_values(chart)
            if off_chart(number, values):
                problems.append(f"A2 {where}: the {field} of {entry['title']!r} shows {number}, which is not "
                                f"in {name}, nor a value of its chart")
    return list(dict.fromkeys(problems))


def links(source: Path, kind: str) -> bool:
    """True when a chapter source uses the token of its app page of this kind."""
    token = f"{kind}_apps_url"
    return source.is_file() and any(m.group(1) == token for m in CH.TOKEN.finditer(source.read_text()))


def run(root: Path, book: B.Book) -> list[str]:
    """Every problem of every configuration, and of every chapter that links a page it lacks."""
    problems: list[str] = []
    for kind, path in apps.configs(root):
        problems += check(root, book, kind, path)
    for slug in book.slugs():
        for kind in apps.KINDS:
            path = apps.config_path(root, kind, CH.nn(slug))
            if links(CH.source(root, slug), kind) and not path.is_file():
                problems.append(f"A3 src/{slug}.qmd links its {apps.NAME[kind]} page, but there is no "
                                f"{path.relative_to(root).as_posix()}")
    return problems


def listing(root: Path, book: B.Book, nn: str) -> int:
    """Print every number of the app pages of one chapter and where its notebook holds it."""
    found = [(kind, path) for kind, path in apps.configs(root) if path.stem == nn]
    built = [(kind, path, pages(root, book, kind, path)) for kind, path in found]
    built = [(kind, path, made) for kind, path, made in built if made is not None]
    if not built:
        print(f"no app configuration for {nn} that stage 05 would build", file=sys.stderr)
        return 1
    rows = 0
    missing = 0
    for kind, path, (notebook, pairs) in built:
        held = NT.notebook_numbers(notebook)
        for chart, entry in pairs:
            values = chart_values(chart)
            for field, number, why in entry_numbers(entry):
                # its own chart first: the place the entry describes, where a reviewer looks
                on_chart = not off_chart(number, values)
                place = why or "; also ".join(p for p in ("its chart" if on_chart else "", held.get(number)) if p) \
                    or None
                rows += 1
                missing += place is None
                print(f"{path.relative_to(root).as_posix()}: {entry['title']} ({field}): "
                      f"{number:>8}  {place or 'NOT FOUND'}")
    print(f"{rows} number(s), {missing} not found.")
    return 1 if missing else 0


def main(argv: list[str]) -> int:
    root, nn = ROOT, None
    args = list(argv)
    try:
        while args:
            flag, value = args.pop(0), args.pop(0)
            if flag == "--root":
                root = Path(value).resolve()
            elif flag == "--numbers":
                nn = CH.nn(value) if value.startswith("ch") and "-" in value else value
            else:
                raise IndexError
    except IndexError:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        book = B.load(root / "book.yml", root=root)
    except B.BookError as exc:
        print(exc, file=sys.stderr)
        return 1
    if nn is not None:
        return listing(root, book, nn)
    linked = [s for s in book.slugs() for k in apps.KINDS if links(CH.source(root, s), k)]
    if not apps.configs(root) and not linked:
        print("SKIP apps (no configuration under companions/apps/ and no chapter links an app page)")
        return 0
    problems = run(root, book)
    for line in problems:
        print(line)
    print(f"apps: {len(apps.configs(root))} configuration(s), {len(problems)} problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
