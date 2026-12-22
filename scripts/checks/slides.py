"""Gate: every lecture deck builds, and every number it shows traces to its notebook (issue #29).

Usage:  python scripts/checks/slides.py [--root DIR]
        python scripts/checks/slides.py [--root DIR] --numbers chNN

A lecture deck is companions/slides/chNN/slides.qmd. Stage 05 renders it with
Quarto, with the live figures of notebooks/<slug>.ipynb and the mind map of
its chapter (code/slides.py). This gate runs on every pull request, so a deck
that would not build, or that shows a number its chapter never printed, never
merges:

  S1  the deck holds no code block: its figures are the live figures of its
      notebook, and the code lives in the notebook
  S2  the deck has no problem that would stop stage 05: its chapter in
      book.yml, its executed notebook, every plot it draws among the figures
      of that notebook, and the mind map it shows
  S3  every number in the text of the deck, speaker notes included, appears in
      its executed notebook: in a cell, in a printed output or in the text of
      a figure (titles, annotations, slider labels; never the plotted data)
  S4  a chapter that links its deck ({{< book slides_url >}}) has one

S3 reads a deck as the numbers gate reads prose (prose_numbers.py): the same
allowlist of years, references, equation numbers, names with digits and
enumerators, and math, links and HTML lines unread. A number is the same
with or without thousands separators and trailing zeros (1,408 and 1408;
0.20 and 0.2). Two kinds of line are not read: a line of the Sources slide (a
heading with the class .sources), whose numbers are volumes and issues, and a
line that names its source by author and year, such as "Hsiang and Jina
(2014", whose numbers are cited rather than computed.

A deck often reads a number off a figure, the value a reader sees on hover,
which no output prints. A line that ends with <!-- num: figure fig9 -->
declares that its numbers are values of the plot fig9: each must then be a
number of that figure's data or text, rounded as the deck writes it (1,408 for
1408.3; 6.0 for 6.029). The plot must be one of the notebook's.

S3 is a floor, not a fact-check. It finds a number the notebook never holds,
but a small number the notebook holds for another reason passes: a deck that
says 13 percent passes when any output prints 13. --numbers lists every
number of one deck with the place where the notebook holds it, so a reviewer
can check each one in its context; the write-slides skill makes that check
part of writing a deck.

A book with no deck and no chapter that links one prints SKIP, so a run over
nothing never reads as a clean result.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
# This gate shares its name with code/slides.py, so code/ goes first on the path, and that
# module is imported before the readers of this folder, which put the folder first again.
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "code"))
import book as B  # noqa: E402
import chapters as CH  # noqa: E402
import slides  # noqa: E402
import prose_numbers as PN  # noqa: E402
import qmd  # noqa: E402

USAGE = "usage: python scripts/checks/slides.py [--root DIR] [--numbers chNN]"
FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*(\S*)")
RAW_BLOCK = re.compile(r"^\{=[\w-]+\}$")
SLIDE = re.compile(r"^#{1,2}\s")
SOURCES = re.compile(r"^#{1,2}\s.*\{[^}]*\.sources\b[^}]*\}\s*$")
FIGURE_LINE = re.compile(r"<!--\s*num:\s*figure\s+([\w-]+)\s*-->")
CITED = re.compile(r"\b[A-Z][\w'\u2019.-]*(?:,? (?:and|&) [A-Z][\w'\u2019.-]*| et al\.)?,? "
                   r"\((?:1[6-9]|20)\d{2}[a-z]?[,;)]")
NUMBER = re.compile(r"\d[\d,.]*")
TEXT_OUTPUTS = ("text/plain", "text/markdown", "text/latex")
FIGURE_SKIP = {"bdata", "uid", "template"}     # encoded arrays, random ids and the theme


def norm(token: str) -> str:
    """A number as the gate compares it: no thousands separators, no trailing zeros."""
    t = token.rstrip(".,").replace(",", "")
    if "." in t:
        t = t.rstrip("0").rstrip(".")
    return t or "0"


def numbers_in(text: str) -> list[str]:
    return [norm(m.group(0)) for m in NUMBER.finditer(text)]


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


def figure_values(notebook: Path, appendix: bool = False) -> dict[str, list[float]]:
    """Every number of each live figure of a notebook, by plot id: the numbers of its data and
    frames, and the numbers written in its text."""
    out: dict[str, list[float]] = {}
    for row in slides.collect(notebook, appendix=appendix):
        fig, values = row["_fig"], []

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
        out[row["id"]] = values
    return out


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


def sources_lines(lines: list[str]) -> set[int]:
    """The line numbers, from 1, of the Sources slide of a deck."""
    inside, out = False, set()
    for n, line in enumerate(lines, start=1):
        if SLIDE.match(line):
            inside = bool(SOURCES.match(line))
        if inside:
            out.add(n)
    return out


def code_blocks(lines: list[str]) -> list[int]:
    """The line numbers of the code blocks of a deck; a raw block such as {=html} is not code."""
    found, fence = [], None
    for n, line in enumerate(lines, start=1):
        m = FENCE.match(line)
        if fence is None and m:
            fence = m.group(1)
            if not RAW_BLOCK.match(m.group(2)):
                found.append(n)
        elif fence is not None and m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) \
                and not m.group(2):
            fence = None
    return found


def deck_numbers(path: Path) -> list[tuple[int, str, str]]:
    """(line, number, why it is not read or "") for every number shown in a deck."""
    raw = path.read_text(encoding="utf-8").splitlines()
    skip = sources_lines(raw)
    out: list[tuple[int, str, str]] = []
    lines, _ = qmd.read(path)
    for line in lines:
        head = PN.LEADING_ENUM.sub(" ", line.head)
        words = PN.LEADING_ENUM.sub(" ", line.text) if line.kind == "heading" else line.text
        shown = [n for n in PN.typed_numbers(f"{head} {words}")]
        shown += [m.group(0).strip("` %") for m in PN.CODE_NUMBER.finditer(line.raw)]
        figure = FIGURE_LINE.search(line.raw)
        why = ("Sources slide" if line.n in skip else f"figure {figure.group(1)}" if figure
               else "cited" if CITED.search(line.raw) else "")
        out += [(line.n, norm(n), why) for n in shown]
    return out


def check_deck(root: Path, book: B.Book, path: Path) -> list[str]:
    where = path.relative_to(root).as_posix()
    problems = [f"S1 {where}:{n}: a code block; a deck shows the live figures of its notebook, and "
                f"its code stays there" for n in code_blocks(path.read_text(encoding="utf-8").splitlines())]
    found = slides.problems(root, book, path)
    problems += [f"S2 {where}: {p}" for p in found]
    slug = slides.chapter_slug(book, path.parent.name)
    notebook = CH.notebook(root, slug) if slug else None
    if notebook is None or not notebook.is_file():
        return problems
    held, figures = notebook_numbers(notebook), None
    name = notebook.relative_to(root).as_posix()
    for n, number, why in deck_numbers(path):
        if why.startswith("figure "):
            figures = figures if figures is not None else figure_values(notebook, path.parent.name.startswith("app"))
            plot = why.removeprefix("figure ")
            if plot not in figures:
                problems.append(f"S3 {where}:{n}: it names the figure {plot}, which {name} does not draw")
            elif number not in held and not rounds_to(number, figures[plot]):
                problems.append(f"S3 {where}:{n}: {number} is not in {name}, nor a value of {plot}")
        elif not why and number not in held:
            problems.append(f"S3 {where}:{n}: {number} is not in {name}")
    return list(dict.fromkeys(problems))


def links_slides(source: Path) -> bool:
    """True when a chapter source uses the token slides_url."""
    return source.is_file() and any(m.group(1) == "slides_url" for m in CH.TOKEN.finditer(source.read_text()))


def run(root: Path, book: B.Book) -> list[str]:
    """Every problem of every deck, and of every chapter that links a deck it lacks."""
    problems: list[str] = []
    decks = slides.decks(root)
    for path in decks:
        problems += check_deck(root, book, path)
    have = {p.parent.name for p in decks}
    for slug in book.slugs():
        if links_slides(CH.source(root, slug)) and CH.nn(slug) not in have:
            problems.append(f"S4 src/{slug}.qmd links its lecture deck, but there is no "
                            f"{slides.deck_path(root, CH.nn(slug)).relative_to(root).as_posix()}")
    return problems


def listing(root: Path, book: B.Book, nn: str) -> int:
    """Print every number of one deck and where its notebook holds it."""
    path = slides.deck_path(root, nn)
    slug = slides.chapter_slug(book, nn)
    if not path.is_file() or slug is None or not CH.notebook(root, slug).is_file():
        print(f"no deck {path.relative_to(root).as_posix()} with an executed notebook", file=sys.stderr)
        return 1
    held = notebook_numbers(CH.notebook(root, slug))
    figures = figure_values(CH.notebook(root, slug), nn.startswith("app"))

    def place(number: str, why: str) -> str | None:
        if why.startswith("figure "):
            plot = why.removeprefix("figure ")
            if number in held:
                return f"{why}; also {held[number]}"
            return why if rounds_to(number, figures.get(plot, [])) else None
        return why or held.get(number)

    rows = deck_numbers(path)
    for n, number, why in rows:
        print(f"{path.relative_to(root).as_posix()}:{n}: {number:>10}  {place(number, why) or 'NOT FOUND'}")
    missing = sum(1 for _, number, why in rows if place(number, why) is None)
    print(f"{len(rows)} number(s), {missing} not found.")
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
                nn = slides.CH.nn(value) if value.startswith("ch") and "-" in value else value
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
    linked = [s for s in book.slugs() if links_slides(CH.source(root, s))]
    if not slides.decks(root) and not linked:
        print("SKIP slides (no deck under companions/slides/ and no chapter links one)")
        return 0
    problems = run(root, book)
    for line in problems:
        print(line)
    print(f"slides: {len(slides.decks(root))} deck(s), {len(problems)} problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
