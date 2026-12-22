"""What the pipeline knows about a chapter: its files and the tokens its source may use.

A chapter is named by its slug, `ch05-the-solow-model` or `appA-math-review`,
listed in the table of contents of book.yml. Every path the stages read or
write is derived here from the slug, so the stages and the checks agree on
where things are:

    src/<slug>.qmd                          the source, written by the author
    data/<nn>/                              its data (nn: ch05, appA)
    data/derived/notebooks/<slug>.ipynb     the notebook built from the source (git-ignored)
    notebooks/<slug>.ipynb                  the executed notebook (committed)

TOKENS. A source never types the address of its own repository, because a book
made from this template lives somewhere else. It writes a token instead, which
stage 02 fills from book.yml:

    {{< book data_url >}}    https://raw.githubusercontent.com/<site repo>/<branch>/data/<nn>/
    {{< book data_dir >}}    data/<nn>
    {{< book data_page_url >}}  https://github.com/<site repo>/blob/<branch>/data/<nn>/, where
                             a reader sees a data file or the data notes on GitHub
    {{< book colab_url >}}   the address that opens this notebook in Colab
    {{< book quiz_url >}}    the address of the quiz page of this chapter, which stage 05
                             builds from companions/quizzes/banks/<nn>.json; the merge gate
                             refuses a chapter that uses it without a bank
    {{< book slides_url >}}  the address of the lecture deck of this chapter, which stage 05
                             renders from companions/slides/<nn>/slides.qmd; the merge gate
                             refuses a chapter that uses it without a deck
    {{< book data_apps_url >}}, {{< book model_apps_url >}}
                             the addresses of the Data Apps and Model Apps pages of this
                             chapter, which stage 05 renders from
                             companions/apps/data_apps/<nn>.json and model_apps/<nn>.json
    {{< book site_url >}}    the address of the website
    {{< book chapter >}}     the chapter number (5) or appendix letter (A)

An unknown token is an error, not an empty string, so a typo cannot ship.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import book as B  # noqa: E402

TOKEN = re.compile(r"\{\{<\s*book\s+([A-Za-z_]+)\s*>\}\}")
SLUG = re.compile(r"(ch(\d{2})|app([A-Z]))-[a-z0-9]+(?:-[a-z0-9]+)*")
QUIZ_PAGE = "quizzes/{nn}.html"   # the quiz of a chapter, relative to the site (stage 05)
SLIDES_PAGE = "slides/{nn}/"      # the lecture deck of a chapter, relative to the site (stage 05)
APPS_PAGE = "apps/{nn}-{kind}-apps.html"   # a Data Apps or Model Apps page, relative to the site (stage 05)


def load(root: Path = ROOT) -> B.Book:
    return B.load(root / "book.yml", root=root)


def parts(slug: str) -> tuple[str, str]:
    """(folder name, label): ('ch05', '5') or ('appA', 'A')."""
    m = SLUG.fullmatch(slug)
    if not m:
        raise ValueError(f"{slug!r} is not a chapter or appendix slug")
    return m.group(1), str(int(m.group(2))) if m.group(2) else m.group(3)


def nn(slug: str) -> str:
    return parts(slug)[0]


def label(slug: str) -> str:
    return parts(slug)[1]


def source(root: Path, slug: str) -> Path:
    return root / "src" / f"{slug}.qmd"


def built(root: Path, slug: str) -> Path:
    return root / "data" / "derived" / "notebooks" / f"{slug}.ipynb"


def notebook(root: Path, slug: str) -> Path:
    return root / "notebooks" / f"{slug}.ipynb"


def data_dir(root: Path, slug: str) -> Path:
    return root / "data" / nn(slug)


def data_files(root: Path, slug: str) -> list[Path]:
    """Every file under data/<nn>/, which is what a chapter may read."""
    d = data_dir(root, slug)
    if not d.is_dir():
        return []
    return sorted(p for p in d.rglob("*")
                  if p.is_file() and p.name != ".DS_Store" and "__pycache__" not in p.parts)


def tokens(book: B.Book, slug: str) -> dict[str, str]:
    site = book.site
    raw = f"https://raw.githubusercontent.com/{site.repo}/{site.branch}/"
    return {
        "data_url": f"{raw}data/{nn(slug)}/",
        "data_dir": f"data/{nn(slug)}",
        "data_page_url": f"https://github.com/{site.repo}/blob/{site.branch}/data/{nn(slug)}/",
        "colab_url": (f"https://colab.research.google.com/github/{site.repo}/blob/"
                      f"{site.branch}/notebooks/{slug}.ipynb"),
        "site_url": site.url,
        "quiz_url": site.url.rstrip("/") + "/" + QUIZ_PAGE.format(nn=nn(slug)),
        "slides_url": site.url.rstrip("/") + "/" + SLIDES_PAGE.format(nn=nn(slug)),
        "data_apps_url": site.url.rstrip("/") + "/" + APPS_PAGE.format(nn=nn(slug), kind="data"),
        "model_apps_url": site.url.rstrip("/") + "/" + APPS_PAGE.format(nn=nn(slug), kind="model"),
        "chapter": label(slug),
    }


def fill(text: str, values: dict[str, str]) -> tuple[str, list[str]]:
    """The text with every token replaced, and the names of unknown tokens."""
    unknown: list[str] = []

    def one(m: re.Match) -> str:
        if m.group(1) not in values:
            unknown.append(m.group(1))
            return m.group(0)
        return values[m.group(1)]

    return TOKEN.sub(one, text), unknown


def build(root: Path, book: B.Book, slug: str):
    """The notebook the source of a chapter builds to, its tokens filled (code/notebook.py).

    Stage 02 writes it, and stage 04 and the notebook gate compare the
    committed notebook with it, so the two can never build a chapter two ways.
    """
    import notebook as NB
    text, unknown = fill(source(root, slug).read_text(), tokens(book, slug))
    if unknown:
        raise NB.BuildError(f"unknown token(s): {', '.join(sorted(set(unknown)))} "
                            f"(tokens: {', '.join(tokens(book, slug))})")
    return NB.build(text, label(slug), slug)


def cli(argv: list[str], usage: str) -> tuple[Path, list[str]]:
    """Read `[--root DIR] [SLUG ...]`: the book folder (default: this repository)
    and the chapters to work on (default: every chapter of book.yml)."""
    root, rest = ROOT, list(argv)
    if "--root" in rest:
        i = rest.index("--root")
        if i + 1 >= len(rest):
            sys.exit(usage)
        root = Path(rest[i + 1]).resolve()
        del rest[i:i + 2]
    if any(a.startswith("-") for a in rest):
        sys.exit(usage)
    return root, rest
