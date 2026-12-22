"""Stage 05: the quiz pages built in build/companions/, and stage 06 putting them on the site (issue #27).

The banks are made here, small and valid, for the fixture book; a test plants one
problem at a time. Stage 06 runs on notebooks given a saved output by hand, as in
test_assemble.py, so no kernel is needed.
"""
from __future__ import annotations

import base64
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "scripts" / "tests" / "fixtures" / "book"
sys.path.insert(0, str(REPO / "code"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import quiz  # noqa: E402
from test_assemble import with_notebooks  # noqa: E402

spec = importlib.util.spec_from_file_location("companions_05", REPO / "code" / "05_companions.py")
C = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = C
spec.loader.exec_module(C)


def item(prefix: str, i: int, kind: str) -> dict:
    """One valid item; its text is unique by its id."""
    tag = f"{prefix}{i:02d}"
    if kind == "tf":
        options = [{"text": "True", "correct": i % 2 == 0, "feedback": f"Feedback on True of {tag}."},
                   {"text": "False", "correct": i % 2 == 1, "feedback": f"Feedback on False of {tag}."}]
    else:
        right = {0, 1} if kind == "multi" else {i % 4}
        options = [{"text": f"Option {k} of item {tag}", "correct": k in right,
                    "feedback": f"Feedback on option {k} of {tag}."} for k in range(4)]
    return {"id": tag, "type": kind, "concept": f"Concept of {tag}", "stem": f"What does item {tag} ask?",
            "options": options, "explanation": f"Why item {tag} has its answer."}


def bank(title: str = "Alpha", chapter: str = "01", book_title: str = "Fixture Book", n: int = 20) -> dict:
    kinds = ["single"] * (n - 7) + ["multi"] * 3 + ["tf"] * 4
    return {"meta": {"chapter": chapter, "chapter_title": title, "book_title": book_title,
                     "minutes": quiz.expected_minutes(n), "pass_pct": 80, "n_items": n},
            "practice": [item("P", i + 1, k) for i, k in enumerate(kinds)],
            "exam": [item("E", i + 1, k) for i, k in enumerate(kinds)]}


def put(root: Path, name: str, data) -> Path:
    path = root / "companions" / "quizzes" / "banks" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data, indent=1), encoding="utf-8")
    return path


@pytest.fixture
def book(tmp_path):
    root = tmp_path / "book"
    shutil.copytree(FIXTURE, root)
    return root


def companions(root, *args):
    return subprocess.run([sys.executable, str(REPO / "code" / "05_companions.py"), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=120)


def assemble(root):
    return subprocess.run([sys.executable, str(REPO / "code" / "06_assemble.py"), "--root", str(root)],
                          capture_output=True, text=True, timeout=120)


def embedded(page: str) -> dict:
    return json.loads(base64.b64decode(re.search(r'id="quiz-bank" type="text/plain">([^<]+)<', page).group(1)))


# --------------------------------------------------------------------------- stage 05
def test_a_valid_bank_becomes_one_page_with_the_book_filled_in(book):
    put(book, "ch01", bank())
    r = companions(book)
    assert r.returncode == 0, r.stderr
    page = (book / "build" / "companions" / "quizzes" / "ch01.html").read_text(encoding="utf-8")
    assert not re.search(r"\{\{[A-Z_0-9]+\}\}", page)
    assert "<title>Chapter 1 Quiz · Fixture Book</title>" in page
    assert embedded(page) == bank()
    assert '<a href="../notebooks/ch01-alpha.html">' in page
    assert json.loads(re.search(r'id="quiz-book" type="application/json">(.*?)<', page).group(1))["author"] \
        == "Test Author"


def test_a_book_without_banks_gets_an_empty_folder(book):
    r = companions(book)
    assert r.returncode == 0, r.stderr
    assert (book / "build" / "companions").is_dir() and not any((book / "build" / "companions").iterdir())


@pytest.mark.parametrize("planted, message", [
    ({**bank(n=25), "meta": {**bank(n=25)["meta"], "minutes": 35}}, "meta.minutes must be 40"),
    (bank(title="Beta"), "meta.chapter_title must be 'Alpha'"),
    (bank(book_title="Another Book"), "meta.book_title must be 'Fixture Book'"),
    (bank(chapter="02"), "meta.chapter must be '01'"),
    ("{not json", "cannot read the bank"),
])
def test_a_bank_with_a_problem_stops_the_stage_and_no_page_is_written(book, planted, message):
    put(book, "ch01", planted)
    r = companions(book)
    assert r.returncode == 1 and message in r.stderr, r.stderr
    assert not (book / "build" / "companions" / "quizzes" / "ch01.html").exists()


def test_a_bank_for_a_chapter_the_book_does_not_have_is_refused(book):
    put(book, "ch09", bank(chapter="09"))
    r = companions(book)
    assert r.returncode == 1 and "no chapter ch09 in the table of contents" in r.stderr


def test_one_broken_bank_stops_every_page(book):
    put(book, "ch01", bank())
    put(book, "ch02", bank(title="Alpha", chapter="02"))     # the title of ch02 is Beta
    r = companions(book)
    assert r.returncode == 1 and "ch02.json" in r.stderr
    assert not (book / "build" / "companions" / "quizzes").exists()


def test_a_deleted_bank_takes_its_page_with_it(book):
    path = put(book, "ch01", bank())
    assert companions(book).returncode == 0
    path.unlink()
    r = companions(book)
    assert r.returncode == 0 and "1 removed" in r.stdout
    assert not (book / "build" / "companions" / "quizzes" / "ch01.html").exists()


def test_a_linked_output_folder_is_refused(book, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (book / "build").mkdir()
    (book / "build" / "companions").symlink_to(elsewhere)
    r = companions(book)
    assert r.returncode != 0 and "symbolic link" in r.stderr


def test_the_page_refuses_an_engine_whose_placeholders_do_not_match(book, tmp_path):
    engine = tmp_path / "engine.html"
    engine.write_text(quiz.ENGINE.read_text(encoding="utf-8") + "{{NEW_THING}}", encoding="utf-8")
    loaded = quiz.B.load(book / "book.yml", root=book)
    with pytest.raises(ValueError, match="NEW_THING"):
        quiz.page(loaded, "ch01-alpha", bank(), engine)


def test_the_translation_menu_follows_book_yml(book):
    loaded = quiz.B.load(book / "book.yml", root=book)
    one = quiz.page(loaded, "ch01-alpha", bank())
    assert one.count('role="menuitemradio"') == 1          # the engine hides a menu of one
    with (book / "book.yml").open("a") as fh:
        fh.write("languages: [es, ja]\n")
    three = quiz.page(quiz.B.load(book / "book.yml", root=book), "ch01-alpha", bank())
    assert three.count('role="menuitemradio"') == 3 and ">Español<" in three and ">日本語<" in three


def test_the_token_quiz_url_points_where_stage_05_puts_the_page(book):
    loaded = quiz.B.load(book / "book.yml", root=book)
    url = quiz.CH.tokens(loaded, "ch01-alpha")["quiz_url"]
    assert url == loaded.site.url.rstrip("/") + "/" + quiz.page_name("ch01")
    assert url.endswith("/quizzes/ch01.html") and "//quizzes" not in url


# --------------------------------------------------------------------------- stage 06
def test_stage_06_puts_the_quiz_on_the_site_and_names_it_in_the_hub(book):
    with_notebooks(book)
    put(book, "ch01", bank())
    assert companions(book).returncode == 0
    r = assemble(book)
    assert r.returncode == 0, r.stderr
    site, hub = book / "build" / "site", book / "build" / "hub"
    assert (site / "quizzes" / "ch01.html").read_bytes() == \
        (book / "build" / "companions" / "quizzes" / "ch01.html").read_bytes()
    assert "quizzes/" in yaml.safe_load((site / "_quarto.yml").read_text())["project"]["resources"]
    entries = {c["id"]: c for p in json.loads((hub / "ai" / "book.json").read_text())["parts"] for c in p["chapters"]}
    assert entries["ch01-alpha"]["quiz_url"].endswith("quizzes/ch01.html")
    assert "quiz_url" not in entries["ch02-beta"]
    llms = (hub / "llms.txt").read_text()
    assert "help a learner reason through an exam question" in llms
    assert f"; quiz {entries['ch01-alpha']['quiz_url']}" in llms


def test_without_a_quiz_the_site_and_the_hub_say_nothing_of_quizzes(book):
    with_notebooks(book)
    assert companions(book).returncode == 0
    assert assemble(book).returncode == 0
    site, hub = book / "build" / "site", book / "build" / "hub"
    assert not (site / "quizzes").exists()
    assert "quizzes/" not in yaml.safe_load((site / "_quarto.yml").read_text())["project"].get("resources", [])
    assert "quiz" not in (hub / "llms.txt").read_text()
    assert "quiz_url" not in (hub / "ai" / "book.json").read_text()


def test_the_quizzes_token_lists_the_built_pages_or_says_there_is_none(book):
    with_notebooks(book)
    for page in ("index", "hub"):
        path = book / "src" / f"{page}.qmd"
        path.write_text(path.read_text() + "\n\n{{< book quizzes >}}\n")
    assert companions(book).returncode == 0 and assemble(book).returncode == 0
    assert "No chapter has a quiz yet." in (book / "build" / "hub" / "index.qmd").read_text()
    put(book, "ch01", bank())
    assert companions(book).returncode == 0 and assemble(book).returncode == 0
    listed = (book / "build" / "hub" / "index.qmd").read_text()
    assert re.search(r"^- \[Chapter 1\. Alpha\]\(https://\S+/quizzes/ch01\.html\)$", listed, re.M)
    assert "No chapter has a quiz yet." not in listed


def test_a_companion_may_not_replace_a_file_of_the_site(book):
    with_notebooks(book)
    stray = book / "build" / "companions" / "notebooks" / "ch01-alpha.ipynb"
    stray.parent.mkdir(parents=True)
    stray.write_text("{}")
    r = assemble(book)
    assert r.returncode != 0 and "would replace a file of the site" in r.stderr
