"""The quiz validator of code/quiz.py and the merge gate scripts/checks/quizzes.py (issue #27).

The validator rules come from macro102 unchanged; each test plants one violation in
a valid bank and expects the rule to name it. The gate runs on a copy of the
fixture book with banks and fact-checks made here.
"""
from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "scripts" / "tests" / "fixtures" / "book"
GATE = REPO / "scripts" / "checks" / "quizzes.py"
sys.path.insert(0, str(REPO / "code"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import quiz  # noqa: E402
from test_companions import bank, put  # noqa: E402

PASSING = 'print("1/1 checks passed")\n'
FAILING = 'import sys\nprint("FAIL k* = 8")\nprint("0/1 checks passed")\nsys.exit(1)\n'


def planted(change) -> dict:
    """A valid bank with one change made by `change(bank)`."""
    b = copy.deepcopy(bank())
    change(b)
    return b


def first(b: dict, set_name: str = "exam", kind: str = "single") -> dict:
    return next(it for it in b[set_name] if it["type"] == kind)


# --------------------------------------------------------------------------- the validator
def test_a_valid_bank_has_no_problem():
    assert quiz.validate(bank()) == []


@pytest.mark.parametrize("change, message", [
    (lambda b: b["meta"].update(n_items=23), "meta.n_items must be a multiple of 5"),
    (lambda b: b["meta"].update(minutes=25), "meta.minutes must be 30 for 20 items"),
    (lambda b: b["meta"].update(pass_pct=70), "meta.pass_pct must be 80"),
    (lambda b: b["meta"].pop("book_title"), "meta: missing 'book_title'"),
    (lambda b: first(b).update(stem="What is $\\beta$ here?"), "'$' is for currency only"),
    (lambda b: first(b).update(stem="Where is \\( k^* here?"), "unbalanced \\( … \\) math delimiters"),
    (lambda b: first(b).update(explanation="Show \\[ y = k"), "unbalanced \\[ … \\] math delimiters"),
    (lambda b: first(b)["options"][0].update(text="When k < 8, it grows"), "bare '<'"),
    (lambda b: first(b).update(stem='A \\"quoted\\" word?'), "literal backslash before a quote"),
    (lambda b: first(b).update(explanation="<script>alert(1)</script>"), "contains '<script'"),
    (lambda b: b["exam"][1].update(id=b["exam"][0]["id"]), "duplicate id"),
    (lambda b: b["exam"][1].update(stem=b["practice"][0]["stem"]), "duplicate stem"),
    (lambda b: first(b)["options"][3].update(correct=True) if not first(b)["options"][3]["correct"]
     else first(b)["options"][0].update(correct=True), "single needs exactly 1 correct"),
    (lambda b: first(b, kind="tf")["options"][0].update(text="Yes"), "tf options must be exactly"),
    (lambda b: [o.update(correct=False) for o in first(b, kind="multi")["options"][1:]],
     "multi needs >= 2 correct"),
    (lambda b: first(b)["options"][2].update(feedback=" "), "empty feedback"),
    (lambda b: b["practice"].pop(), "practice: has 19 items, expected 20"),
    (lambda b: first(b).update(type="essay"), "type must be one of"),
])
def test_each_rule_names_its_violation(change, message):
    errors = quiz.validate(planted(change))
    assert any(message in e for e in errors), errors


def test_a_dollar_before_a_digit_is_currency_and_allowed():
    assert quiz.validate(planted(lambda b: first(b).update(stem="Is $5 a lot?"))) == []


def test_a_cue_is_a_warning_and_never_a_problem():
    def every_key_first(b):
        for it in b["exam"]:
            if it["type"] == "single":
                for k, o in enumerate(it["options"]):
                    o["correct"] = k == 0
    b = planted(every_key_first)
    assert quiz.validate(b) == []
    assert any("single key positions unbalanced" in w for w in quiz.cue_warnings(b))


# --------------------------------------------------------------------------- the gate
@pytest.fixture
def book(tmp_path):
    root = tmp_path / "book"
    shutil.copytree(FIXTURE, root)
    return root


def check_script(root: Path, name: str, text: str) -> Path:
    path = root / "companions" / "quizzes" / "checks" / f"{name}_factcheck.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def gate(root, *args):
    return subprocess.run([sys.executable, str(GATE), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=300)


def test_a_book_without_quizzes_skips(book):
    r = gate(book)
    assert r.returncode == 0 and r.stdout.startswith("SKIP quizzes"), r.stdout


def test_a_valid_bank_with_a_passing_fact_check_passes(book):
    put(book, "ch01", bank())
    check_script(book, "ch01", PASSING)
    r = gate(book)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "fact-check ch01_factcheck.py: 1/1 checks passed" in r.stdout
    assert "1 bank(s), 1 fact-check(s) passed," in r.stdout and "0 problem(s)." in r.stdout


def test_q1_a_bank_with_a_problem_fails(book):
    put(book, "ch01", bank(title="Beta"))
    check_script(book, "ch01", PASSING)
    r = gate(book)
    assert r.returncode == 1 and "Q1 companions/quizzes/banks/ch01.json: meta.chapter_title" in r.stdout


def test_q1_a_bank_that_is_not_json_fails(book):
    put(book, "ch01", "{")
    check_script(book, "ch01", PASSING)
    r = gate(book)
    assert r.returncode == 1 and "cannot read the bank" in r.stdout


def test_q2_a_bank_without_its_fact_check_fails(book):
    put(book, "ch01", bank())
    r = gate(book)
    assert r.returncode == 1 and "Q2 companions/quizzes/banks/ch01.json: no fact-check" in r.stdout


def test_q3_a_failing_fact_check_fails_and_says_why(book):
    put(book, "ch01", bank())
    check_script(book, "ch01", FAILING)
    r = gate(book)
    assert r.returncode == 1 and "Q3 companions/quizzes/checks/ch01_factcheck.py failed: 0/1 checks passed" in r.stdout


def test_q3_a_fact_check_runs_isolated_from_the_environment(book, monkeypatch):
    put(book, "ch01", bank())
    check_script(book, "ch01", 'import os, sys\nsys.exit(1 if "QUIZ_PLANTED" in os.environ.get("PYTHONPATH", "") '
                               'and any("QUIZ_PLANTED" in p for p in sys.path) else 0)\n')
    monkeypatch.setenv("PYTHONPATH", "/QUIZ_PLANTED")
    assert gate(book).returncode == 0                    # -I ignores PYTHONPATH


def test_q4_a_chapter_that_links_a_quiz_it_does_not_have_fails(book):
    source = book / "src" / "ch02-beta.qmd"
    with source.open("a") as fh:
        fh.write("\n[Open Quiz]({{< book quiz_url >}})\n")
    r = gate(book)
    assert r.returncode == 1 and "Q4 src/ch02-beta.qmd links its quiz, but there is no bank" in r.stdout


def test_q5_a_fact_check_without_its_bank_fails(book):
    check_script(book, "ch02", PASSING)
    r = gate(book)
    assert r.returncode == 1 and "Q5 companions/quizzes/checks/ch02_factcheck.py: no bank" in r.stdout


def test_a_cue_warning_is_printed_and_does_not_fail(book):
    def every_key_first(b):
        for it in b["exam"]:
            if it["type"] == "single":
                for k, o in enumerate(it["options"]):
                    o["correct"] = k == 0
    put(book, "ch01", planted(every_key_first))
    check_script(book, "ch01", PASSING)
    r = gate(book)
    assert r.returncode == 0 and "WARN companions/quizzes/banks/ch01.json: exam: single key positions" in r.stdout


def test_the_gate_refuses_an_unknown_option(book):
    assert gate(book, "--everything").returncode == 2


def test_the_real_book_passes_and_runs_both_fact_checks():
    r = subprocess.run([sys.executable, str(GATE)], capture_output=True, text=True, timeout=300, cwd=REPO)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "fact-check ch01_factcheck.py" in r.stdout and "fact-check ch05_factcheck.py" in r.stdout
