"""The author tools of the write-quiz skill, code/tools/quizzes.py (issue #27)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "code" / "tools" / "quizzes.py"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_companions import bank  # noqa: E402

spec = importlib.util.spec_from_file_location("quiz_tools", TOOL)
T = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = T
spec.loader.exec_module(T)


def test_a_chapter_is_named_by_number_folder_slug_range_or_all():
    real = T.B.load(REPO / "book.yml", root=REPO)
    ch1, ch5 = "ch01-introduction-to-macroeconomics", "ch05-the-solow-growth-model"
    assert T.select(real, ["5"]) == T.select(real, ["ch05"]) == T.select(real, [ch5]) == [ch5]
    assert T.select(real, ["all"]) == T.select(real, ["1-5"]) == T.select(real, ["5,1"]) == [ch1, ch5]
    with pytest.raises(SystemExit, match="no chapter 3"):
        T.select(real, ["3"])


@pytest.mark.parametrize("units, n_items, minutes", [(3, 20, 30), (20, 20, 30), (21, 25, 40), (26, 30, 45),
                                                      (36, 40, 60), (55, 40, 60)])
def test_the_size_of_a_quiz_follows_the_formula_of_the_skill(units, n_items, minutes):
    assert T.size_quiz(units) == (n_items, minutes)


def test_inspect_gives_the_sizes_macro102_gave_for_the_two_sample_chapters():
    info = {s: T.inspect(REPO, s) for s in ("ch01-introduction-to-macroeconomics", "ch05-the-solow-growth-model")}
    assert info["ch01-introduction-to-macroeconomics"]["sizing"] == {"n_items": 30, "minutes": 45, "pass_pct": 80}
    assert info["ch05-the-solow-growth-model"]["sizing"] == {"n_items": 20, "minutes": 30, "pass_pct": 80}
    assert info["ch05-the-solow-growth-model"]["title"] == "The Solow Growth Model"
    assert all(i["existing"]["bank"] and i["existing"]["factcheck"] for i in info.values())


def test_format_numbers_the_ids_in_display_order_and_keeps_the_bank():
    b = bank()
    b["exam"].insert(0, b["exam"].pop())                  # move the last item first
    laid = json.loads(T.dumps(T.renumber(json.loads(json.dumps(b)))))
    assert [it["id"] for it in laid["exam"]] == [f"E{k:02d}" for k in range(1, 21)]
    assert [it["stem"] for it in laid["exam"]] == [it["stem"] for it in b["exam"]]


def test_both_sample_banks_are_already_in_the_house_layout():
    for name in ("ch01", "ch05"):
        path = REPO / "companions" / "quizzes" / "banks" / f"{name}.json"
        text = path.read_text(encoding="utf-8")
        assert T.dumps(T.renumber(json.loads(text))) == text


def test_check_reports_the_bank_and_its_fact_check():
    r = subprocess.run([sys.executable, str(TOOL), "check", "5"], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Bank OK: companions/quizzes/banks/ch05.json" in r.stdout and "fact-check: 103/103" in r.stdout


@pytest.mark.parametrize("args", [[], ["build", "5"], ["format", "all"], ["check", "5", "--table"], ["inspect"]])
def test_a_wrong_command_line_is_refused(args):
    r = subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True, timeout=120)
    assert r.returncode == 2, r.stdout + r.stderr
