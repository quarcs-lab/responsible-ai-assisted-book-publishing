"""book.yml and its loader, code/book.py (issue #4).

Each test breaks one thing in an otherwise good book.yml and asserts that the
loader names it. The last tests hold the committed book.yml itself to the
loader, and the command line to its exit codes.
"""
from __future__ import annotations

import copy
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("book_under_test", REPO / "code" / "book.py")
B = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = B  # dataclasses look their module up while the class is built
spec.loader.exec_module(B)

GOOD = {
    "book": {"title": "A Book", "subtitle": "Sub", "author": "A. Writer", "year": 2026,
             "language": "en", "description": "About it."},
    "license": {"content": "CC BY-NC 4.0", "content_url": "https://creativecommons.org/licenses/by-nc/4.0/",
                "code": "MIT", "credit": "Adapted from X."},
    "public": {
        "site": {"repo": "org/book-site", "url": "https://org.github.io/book-site/", "checkout": "../book-site"},
        "hub": {"repo": "org/book-hub", "url": "https://org.github.io/book-hub/", "checkout": "../book-hub"},
    },
    "toc": {"parts": [{"title": "Part I", "chapters": ["ch01-intro", "ch02-growth"]}],
            "appendices": ["appA-math-review"]},
    "languages": ["es", "ja"],
    "companion_guard": {"enabled": False, "source": "", "source_url": ""},
}


@pytest.fixture
def root(tmp_path):
    (tmp_path / "src").mkdir()
    for slug in ("ch01-intro", "ch02-growth", "appA-math-review"):
        (tmp_path / "src" / f"{slug}.qmd").write_text("# x\n")
    return tmp_path


def check(data, root):
    return B.validate(data, root)


def broken(**changes):
    """GOOD with dotted keys replaced; a value of ... deletes the key."""
    data = copy.deepcopy(GOOD)
    for dotted, value in changes.items():
        *path, last = dotted.split("__")
        node = data
        for key in path:
            node = node[key]
        if value is ...:
            del node[last]
        else:
            node[last] = value
    return data


def test_a_good_book_loads(root):
    book, problems = check(GOOD, root)
    assert problems == []
    assert book.slugs() == ["ch01-intro", "ch02-growth", "appA-math-review"]
    assert book.source("ch01-intro") == root / "src" / "ch01-intro.qmd"
    assert book.site.checkout == (root / ".." / "book-site").resolve()
    assert book.languages == ("es", "ja") and not book.guard.enabled
    assert book.site.branch == "main"


@pytest.mark.parametrize("changes, needle", [
    ({"book__titel": "typo"}, "unknown key 'titel'"),
    ({"langauges": ["es"]}, "unknown key 'langauges'"),
    ({"book__title": ...}, "missing key 'title'"),
    ({"book__title": "  "}, "book.title: must be non-empty text"),
    ({"book__year": "2026"}, "book.year"),
    ({"book__year": True}, "book.year"),
    ({"book__language": "eng"}, "two-letter"),
    ({"license__content_url": "http://example.org"}, "https://"),
    ({"public__site__repo": "not-a-repo"}, "OWNER/NAME"),
    ({"public__hub__url": "ftp://x"}, "https://"),
    ({"public__site__branch": "main; rm -rf"}, "not a branch name"),
    ({"public__site__checkout": "site"}, "inside this repository"),
    ({"public__site__checkout": "."}, "inside this repository"),
    ({"public__hub__repo": "org/book-site"}, "different repositories"),
    ({"public__hub__checkout": "../book-site"}, "different checkouts"),
    ({"toc__parts": [{"title": "P", "chapters": ["chapter-one"]}]}, "not a source name"),
    ({"toc__appendices": ["appendix-a"]}, "not a source name"),
    ({"toc__parts": [{"title": "P", "chapters": ["ch03-missing"]}]}, "no source file src/ch03-missing.qmd"),
    ({"toc__parts": [{"title": "P", "chapters": ["ch01-intro", "ch01-intro"]}]}, "listed more than once"),
    ({"toc__parts": [{"chapters": ["ch01-intro"]}]}, "missing key 'title'"),
    ({"languages": [False]}, "quote it"),
    ({"languages": ["en"]}, "language of the book itself"),
    ({"languages": ["es", "es"]}, "listed twice"),
    ({"companion_guard__enabled": "yes"}, "not true or false"),
    ({"companion_guard__enabled": True}, "needs a source"),
    ({"companion_guard__source_url": "www.x.org"}, "https://"),
])
def test_each_problem_is_named(root, changes, needle):
    book, problems = check(broken(**changes), root)
    assert book is None
    assert any(needle in p for p in problems), problems


def test_every_problem_is_reported_at_once(root):
    data = broken(book__titel="typo", public__site__repo="bad", languages=["english"])
    _, problems = check(data, root)
    assert len(problems) >= 3, problems


def test_the_guard_on_with_its_source_loads(root):
    data = broken(companion_guard={"enabled": True, "source": "Jones (2024)",
                                   "source_url": "https://wwnorton.com/books/9781324063612"})
    book, problems = check(data, root)
    assert problems == [] and book.guard.enabled and book.guard.source == "Jones (2024)"


def test_optional_sections_may_be_absent(root):
    data = broken(languages=..., companion_guard=..., license__credit=..., book__subtitle=...)
    book, problems = check(data, root)
    assert problems == [] and book.languages == () and book.credit == ""


def test_load_reports_unreadable_yaml(tmp_path):
    (tmp_path / "book.yml").write_text("book: [unclosed\n")
    with pytest.raises(B.BookError, match="not valid YAML"):
        B.load(tmp_path / "book.yml")


def test_load_raises_with_every_problem(root):
    (root / "book.yml").write_text(yaml.safe_dump(broken(book__year="soon", languages=["xx", "xx"])))
    with pytest.raises(B.BookError) as err:
        B.load(root / "book.yml")
    assert len(err.value.problems) == 2


# ------------------------------------------------------------- the real file ---
def test_the_committed_book_yml_is_valid():
    book = B.load(REPO / "book.yml")
    assert book.title and book.site.repo != book.hub.repo


def test_check_exits_zero_on_the_real_file_and_prints_a_summary():
    r = subprocess.run([sys.executable, str(REPO / "code" / "book.py"), "check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "book.yml is valid" in r.stdout and "companion guard" in r.stdout


def test_check_without_the_subcommand_is_a_usage_error():
    r = subprocess.run([sys.executable, str(REPO / "code" / "book.py")], capture_output=True, text=True)
    assert r.returncode == 2
