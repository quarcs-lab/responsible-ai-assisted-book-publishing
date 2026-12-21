"""The `% src:` format, read by the number gate and written by the inlining tool (issue #42).

Both `scripts/checks/inlined_numbers.py` and `code/tools/inline_estimates.py`
split a provenance comment into (macro, value) pairs. A value may itself hold a
comma, as a list of goals does ("SDG 16, SDG 15 and SDG 10"), so a pair ends
only where the next one starts. These tests hold both readers to that, and to
still failing when a value inside such a list is wrong.

This is a core test: it loads the two files by path and imports nothing from
`code/`, so it runs unchanged in every project made from the template.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GATE = load("inlined_numbers_under_test", "scripts/checks/inlined_numbers.py")
TOOL = load("inline_estimates_under_test", "code/tools/inline_estimates.py")

MACROS = {"goalList": "SDG 16, SDG 15 and SDG 10", "betaMain": "0.42"}
LINE = ("The goals are SDG 16, SDG 15 and SDG 10, and the slope is 0.42."
        "  % src: goalList=SDG 16, SDG 15 and SDG 10, betaMain=0.42")


def test_the_tool_reads_a_value_that_holds_a_comma():
    prose, pairs = TOOL.split_annotation(LINE)
    assert prose.endswith("the slope is 0.42.")
    assert pairs == [("goalList", "SDG 16, SDG 15 and SDG 10"), ("betaMain", "0.42")]


def test_the_gate_passes_a_list_value_that_matches(tmp_path):
    tex = tmp_path / "manuscript.tex"
    tex.write_text(LINE + "\n")
    assert GATE.check_file(tex, MACROS) == (1, 0)


def test_the_gate_still_fails_a_wrong_value_inside_the_list(tmp_path):
    tex = tmp_path / "manuscript.tex"
    tex.write_text(LINE.replace("SDG 15 and", "SDG 14 and", 1) + "\n")
    seen, failures = GATE.check_file(tex, MACROS)
    assert seen == 1 and failures >= 1


def test_the_gate_still_fails_when_the_pipeline_moved(tmp_path):
    tex = tmp_path / "manuscript.tex"
    tex.write_text(LINE + "\n")
    moved = dict(MACROS, goalList="SDG 16, SDG 14 and SDG 10")
    seen, failures = GATE.check_file(tex, moved)
    assert seen == 1 and failures >= 1


def test_plain_pairs_split_as_before():
    _, pairs = TOOL.split_annotation("x 1.2 and 3.4.  % src: aa=1.2, bb=3.4")
    assert pairs == [("aa", "1.2"), ("bb", "3.4")]
