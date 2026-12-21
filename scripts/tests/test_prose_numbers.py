"""The numbers gate on chapter sources (issue #11): no number is typed into prose by hand.

The allowlist is tested as a table of sentences, and each rule (N1, N2, N3) on
a small chapter written here.
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CHECKS = ROOT / "scripts" / "checks"
sys.path.insert(0, str(CHECKS))
spec = importlib.util.spec_from_file_location("prose_numbers", CHECKS / "prose_numbers.py")
N = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = N
spec.loader.exec_module(N)


def write(tmp_path, text, name="ch01-test.qmd"):
    path = tmp_path / name
    path.write_text(text)
    return path


@pytest.mark.parametrize("text", [
    "Chapter 5 and Fig. 3 show it.",
    "See Figs. 2 and 3, Sections 5.2-5.4, Appendix C.5 and Appendix A.",
    "Putting (1) into (2) gives (12a).",
    "From 1929 to 2008-2009, in the 1970s and 2009's slump.",
    "In 1960-89 and 1990\u20132019.",
    "G7, COVID-19, CO2, 3D charts and Q1 data.",
    "In the 20th century.",
    "Part II, Problem 3, Step 2, page 14 and pp. 3-5.",
    "Check 5 of the code, and Checks 1 and 2.",
    "The rule of 70 and the Rule of 72.",
])
def test_allowed_digits(text):
    assert N.typed_numbers(text) == []


@pytest.mark.parametrize("text,found", [
    ("It grew 2.3 percent.", ["2.3"]),
    ("About 17 percent in 1933.", ["17"]),
    ("The 1,000 islanders.", ["1,000"]),
    ("A ratio of 0.4.", ["0.4"]),
    ("In 1950, 45 countries.", ["45"]),
    ("The 1,950 boats and 2008.5 units.", ["1,950", "2008.5"]),
    ("A 2010% rise.", ["2010"]),
    ("We checked 5 values.", ["5"]),
    ("A rule of 71 and 70 rules.", ["71", "70"]),
])
def test_typed_numbers_are_found(text, found):
    assert N.typed_numbers(text) == found


def numbers(tmp_path, capsys, text, keys=frozenset()):
    errors = N.check_file(write(tmp_path, text), set(keys))
    return errors, capsys.readouterr().out


def test_number_in_prose_is_n1(tmp_path, capsys):
    errors, out = numbers(tmp_path, capsys, "# Title\n\nOutput grew 2.3 percent.\n")
    assert errors == 1 and "N1 number typed in prose: 2.3" in out


def test_number_in_a_heading_list_and_hint_is_found(tmp_path, capsys):
    text = "## The 3 facts\n\n- a gap of 40 percent\n\n<details>\n\nIt is 0.6.\n\n</details>\n"
    errors, out = numbers(tmp_path, capsys, text)
    assert errors == 3 and ": 3" in out and ": 40" in out and ": 0.6" in out


def test_enumerators_are_not_numbers(tmp_path, capsys):
    text = "## 5.2 The model\n\n**1.** Why?\n\n**3. Capital.** It wears out.\n\n1. first\n2. second\n"
    assert numbers(tmp_path, capsys, text)[0] == 0


def test_code_math_and_links_are_not_read(tmp_path, capsys):
    text = ("The share is $\\bar{s} = 0.4$ and [the data](https://x.org/v2/2024.csv).\n\n"
            "```{python}\nprint(\"Output grew 2.3 percent.\")\n```\n")
    assert numbers(tmp_path, capsys, text)[0] == 0


def test_number_alone_in_a_code_span_is_n2(tmp_path, capsys):
    errors, out = numbers(tmp_path, capsys, "The slope is `0.42` here.\n")
    assert errors == 1 and "N2 number in a code span" in out


def test_a_cited_line_may_quote_a_constant(tmp_path, capsys):
    assert numbers(tmp_path, capsys, "The table covers 185 countries [@feenstra2015].\n")[0] == 0
    assert numbers(tmp_path, capsys, "As @feenstra2015 report, 185 countries.\n")[0] == 0


def test_a_cross_reference_is_not_a_citation(tmp_path, capsys):
    errors, _ = numbers(tmp_path, capsys, "As @fig-growth shows, it grew 2.3 percent.\n")
    assert errors == 1


def test_cited_waiver_needs_a_known_key(tmp_path, capsys):
    line = "The table covers 185 countries. <!-- num: cited feenstra2015 -->\n"
    assert numbers(tmp_path, capsys, line, {"feenstra2015"})[0] == 0
    errors, out = numbers(tmp_path, capsys, line)
    assert errors == 1 and "N3 waiver cites feenstra2015" in out


def test_numbers_main_reads_the_bib(tmp_path, capsys):
    bib = tmp_path / "refs.bib"
    bib.write_text("@book{feenstra2015,\n  title = {T},\n}\n")
    src = write(tmp_path, "It covers 185 countries. <!-- num: cited feenstra2015 -->\n")
    assert N.main(["--bib", str(bib), str(src)]) == 0
    assert N.main(["--bib", str(tmp_path / "none.bib"), str(src)]) == 1
    assert N.main(["--bib"]) == 2 and N.main(["--strict"]) == 2
