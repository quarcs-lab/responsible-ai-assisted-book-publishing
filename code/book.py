"""Load book.yml, the one file that says what the book is, and refuse a bad one.

    python code/book.py check     print what book.yml says; exit 1 on any problem

Every tool that needs the title, the licenses, the public repositories, the
table of contents, the home-page languages or the copyright-guard switch calls
`load()`, so a fact about the book is typed once, in book.yml, and read the
same way everywhere.

ALL PROBLEMS AT ONCE. `load()` collects every problem it finds and raises them
together, so a person fixing book.yml sees the whole list on the first run
rather than one error per run.

UNKNOWN KEYS ARE ERRORS. A misspelt key (`langauges:`) would otherwise be read
as absent, and the book would quietly lose its translations. A key this loader
does not know is a problem, not a comment.

A table-of-contents entry must name a source that exists, src/<slug>.qmd, so a
chapter can never be listed on the site without its file, nor a file be
renamed without the contents following it.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
BOOK_YML = ROOT / "book.yml"
SOURCES = "src"

REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+")
URL = re.compile(r"https://[^\s/]+(/\S*)?")
LANGUAGE = re.compile(r"[a-z]{2}")
CHAPTER = re.compile(r"ch\d{2}-[a-z0-9]+(-[a-z0-9]+)*")
APPENDIX = re.compile(r"app[A-Z]-[a-z0-9]+(-[a-z0-9]+)*")

# Every key the loader knows, by section; anything else is a problem.
KEYS = {
    "": {"book", "license", "public", "toc", "languages", "companion_guard"},
    "book": {"title", "subtitle", "author", "year", "language", "description"},
    "license": {"content", "content_url", "code", "credit"},
    "public": {"site", "hub"},
    "public.site": {"repo", "url", "checkout", "branch"},
    "public.hub": {"repo", "url", "checkout", "branch"},
    "toc": {"parts", "appendices"},
    "toc.parts[]": {"title", "chapters"},
    "companion_guard": {"enabled", "source", "source_url"},
}
REQUIRED = {
    "": {"book", "license", "public", "toc"},
    "book": {"title", "author", "year", "language"},
    "license": {"content", "content_url", "code"},
    "public": {"site", "hub"},
    "public.site": {"repo", "url", "checkout"},
    "public.hub": {"repo", "url", "checkout"},
    "toc": {"parts", "appendices"},
    "toc.parts[]": {"title", "chapters"},
}


class BookError(Exception):
    """book.yml is malformed; `problems` lists every reason."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("book.yml has {} problem(s):\n  - {}".format(
            len(problems), "\n  - ".join(problems)))


@dataclass(frozen=True)
class Public:
    """One public repository the book publishes into."""
    repo: str
    url: str
    checkout: Path
    branch: str = "main"


@dataclass(frozen=True)
class Part:
    title: str
    chapters: tuple[str, ...]


@dataclass(frozen=True)
class Guard:
    enabled: bool
    source: str
    source_url: str


@dataclass(frozen=True)
class Book:
    title: str
    subtitle: str
    author: str
    year: int
    language: str
    description: str
    license_content: str
    license_content_url: str
    license_code: str
    credit: str
    site: Public
    hub: Public
    parts: tuple[Part, ...]
    appendices: tuple[str, ...]
    languages: tuple[str, ...]
    guard: Guard
    root: Path

    def slugs(self) -> list[str]:
        """Every chapter and appendix, in reading order."""
        return [s for p in self.parts for s in p.chapters] + list(self.appendices)

    def source(self, slug: str) -> Path:
        return self.root / SOURCES / f"{slug}.qmd"


# --------------------------------------------------------------------------- #
# Validation: pure functions over the parsed YAML, so tests need no files
# --------------------------------------------------------------------------- #
def _keys(section: str, value, problems: list[str]) -> dict:
    """Check that a section is a mapping with only known and all required keys."""
    where = section.replace("[]", "") or "book.yml"
    if not isinstance(value, dict):
        problems.append(f"{where}: must be a mapping of keys to values")
        return {}
    for key in sorted(set(value) - KEYS[section]):
        problems.append(f"{where}: unknown key {key!r}")
    for key in sorted(REQUIRED.get(section, set()) - set(value)):
        problems.append(f"{where}: missing key {key!r}")
    return value


def _text(where: str, value, problems: list[str], required: bool = True) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()):
        problems.append(f"{where}: must be {'non-empty ' if required else ''}text")
        return ""
    return value.strip()


def _public(name: str, value, root: Path, problems: list[str]) -> Public:
    v = _keys(f"public.{name}", value, problems)
    repo = _text(f"public.{name}.repo", v.get("repo"), problems)
    if repo and not REPO.fullmatch(repo):
        problems.append(f"public.{name}.repo: {repo!r} is not OWNER/NAME")
    url = _text(f"public.{name}.url", v.get("url"), problems)
    if url and not URL.fullmatch(url):
        problems.append(f"public.{name}.url: {url!r} is not an https:// address")
    checkout = _text(f"public.{name}.checkout", v.get("checkout"), problems)
    path = (root / checkout).resolve() if checkout else root
    if checkout and (path == root.resolve() or root.resolve() in path.parents):
        problems.append(f"public.{name}.checkout: {checkout!r} is inside this "
                        "repository; the public checkout must be a sibling folder")
    branch = _text(f"public.{name}.branch", v.get("branch", "main"), problems)
    if branch and not re.fullmatch(r"[A-Za-z0-9._/-]+", branch):
        problems.append(f"public.{name}.branch: {branch!r} is not a branch name")
    return Public(repo, url, path, branch)


def _slug_list(where: str, value, pattern: re.Pattern, problems: list[str]) -> tuple[str, ...]:
    if not isinstance(value, list):
        problems.append(f"{where}: must be a list of source names")
        return ()
    out = []
    for slug in value:
        if not isinstance(slug, str) or not pattern.fullmatch(slug):
            problems.append(f"{where}: {slug!r} is not a source name such as "
                            f"{'ch05-the-solow-model' if pattern is CHAPTER else 'appA-math-review'}")
        else:
            out.append(slug)
    return tuple(out)


def validate(data, root: Path = ROOT, check_files: bool = True) -> tuple[Book | None, list[str]]:
    """Return (Book, []) for a good book.yml, or (None, problems) for a bad one."""
    problems: list[str] = []
    top = _keys("", data, problems)

    b = _keys("book", top.get("book", {}), problems)
    title = _text("book.title", b.get("title"), problems)
    subtitle = _text("book.subtitle", b.get("subtitle"), problems, required=False)
    author = _text("book.author", b.get("author"), problems)
    description = _text("book.description", b.get("description"), problems, required=False)
    year = b.get("year")
    if not isinstance(year, int) or isinstance(year, bool) or not 1900 <= year <= 2200:
        problems.append(f"book.year: {year!r} is not a year")
        year = 0
    language = _text("book.language", b.get("language"), problems)
    if language and not LANGUAGE.fullmatch(language):
        problems.append(f"book.language: {language!r} is not a two-letter code")

    lic = _keys("license", top.get("license", {}), problems)
    content = _text("license.content", lic.get("content"), problems)
    content_url = _text("license.content_url", lic.get("content_url"), problems)
    if content_url and not URL.fullmatch(content_url):
        problems.append(f"license.content_url: {content_url!r} is not an https:// address")
    code = _text("license.code", lic.get("code"), problems)
    credit = _text("license.credit", lic.get("credit"), problems, required=False)

    pub = _keys("public", top.get("public", {}), problems)
    site = _public("site", pub.get("site", {}), root, problems)
    hub = _public("hub", pub.get("hub", {}), root, problems)
    if site.repo and site.repo == hub.repo:
        problems.append("public: the site and the hub must be different repositories")
    if site.checkout == hub.checkout and site.checkout != root:
        problems.append("public: the site and the hub must have different checkouts")

    toc = _keys("toc", top.get("toc", {}), problems)
    parts = []
    raw_parts = toc.get("parts", [])
    if not isinstance(raw_parts, list):
        problems.append("toc.parts: must be a list of parts")
        raw_parts = []
    for i, raw in enumerate(raw_parts, 1):
        p = _keys("toc.parts[]", raw, problems)
        ptitle = _text(f"toc.parts[{i}].title", p.get("title"), problems)
        parts.append(Part(ptitle, _slug_list(f"toc.parts[{i}].chapters",
                                             p.get("chapters", []), CHAPTER, problems)))
    appendices = _slug_list("toc.appendices", toc.get("appendices", []), APPENDIX, problems)
    every = [s for p in parts for s in p.chapters] + list(appendices)
    for slug in sorted({s for s in every if every.count(s) > 1}):
        problems.append(f"toc: {slug!r} is listed more than once")
    if check_files:
        for slug in every:
            if not (root / SOURCES / f"{slug}.qmd").is_file():
                problems.append(f"toc: {slug!r} has no source file {SOURCES}/{slug}.qmd")

    languages = top.get("languages", [])
    if languages is None:
        languages = []
    if not isinstance(languages, list):
        problems.append("languages: must be a list of two-letter codes")
        languages = []
    for lang in languages:
        if not isinstance(lang, str) or not LANGUAGE.fullmatch(lang):
            problems.append(f"languages: {lang!r} is not a two-letter code "
                            "(quote it if YAML read it as something else)")
        elif lang == language:
            problems.append(f"languages: {lang!r} is the language of the book itself")
    if len(set(map(str, languages))) != len(languages):
        problems.append("languages: a language is listed twice")

    g = top.get("companion_guard", {}) or {}
    g = _keys("companion_guard", g, problems)
    enabled = g.get("enabled", False)
    if not isinstance(enabled, bool):
        problems.append(f"companion_guard.enabled: {enabled!r} is not true or false")
        enabled = False
    source = _text("companion_guard.source", g.get("source"), problems, required=False)
    source_url = _text("companion_guard.source_url", g.get("source_url"), problems, required=False)
    if enabled and not source:
        problems.append("companion_guard: enabled needs a source, the textbook the book follows")
    if enabled and not source_url:
        problems.append("companion_guard: enabled needs a source_url for the source notes")
    if source_url and not URL.fullmatch(source_url):
        problems.append(f"companion_guard.source_url: {source_url!r} is not an https:// address")

    if problems:
        return None, problems
    return Book(title, subtitle, author, year, language, description, content,
                content_url, code, credit, site, hub, tuple(parts), appendices,
                tuple(languages), Guard(enabled, source, source_url), root), []


def load(path: Path = BOOK_YML, root: Path | None = None, check_files: bool = True) -> Book:
    """Read and validate book.yml; raise BookError listing every problem."""
    root = root or path.resolve().parent
    try:
        data = yaml.safe_load(path.read_text())
    except FileNotFoundError:
        raise BookError([f"{path.name} not found at {path}"]) from None
    except yaml.YAMLError as exc:
        raise BookError([f"{path.name} is not valid YAML: {exc}"]) from None
    book, problems = validate(data, root, check_files)
    if problems:
        raise BookError(problems)
    return book


def summary(book: Book) -> list[str]:
    lines = [
        f"{book.title} by {book.author} ({book.year}, language {book.language})",
        f"content license {book.license_content}, code license {book.license_code}",
        f"site {book.site.repo} -> {book.site.url} (checkout {book.site.checkout})",
        f"hub  {book.hub.repo} -> {book.hub.url} (checkout {book.hub.checkout})",
    ]
    if book.parts or book.appendices:
        for part in book.parts:
            lines.append(f"part {part.title!r}: {', '.join(part.chapters) or 'no chapter'}")
        if book.appendices:
            lines.append(f"appendices: {', '.join(book.appendices)}")
    else:
        lines.append("table of contents: empty (no chapter listed yet)")
    lines.append(f"home-page languages: {', '.join(book.languages) or 'none'}")
    lines.append("companion guard: " + (f"on, source {book.guard.source}"
                                         if book.guard.enabled else "off"))
    return lines


def main(argv: list[str]) -> int:
    if argv != ["check"]:
        print(__doc__.splitlines()[2].strip(), file=sys.stderr)
        return 2
    try:
        book = load()
    except BookError as exc:
        print(exc, file=sys.stderr)
        return 1
    print("book.yml is valid:")
    for line in summary(book):
        print(f"  {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
