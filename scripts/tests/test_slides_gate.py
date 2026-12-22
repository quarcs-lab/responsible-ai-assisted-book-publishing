"""scripts/checks/slides.py: the merge gate of the lecture decks (issue #29).

Each rule is planted in a copy of the fixture book, whose chapter ch01-alpha has a
notebook made here: a printed output, a table, a figure with text and data, and a cell
of code. The gate runs as CI runs it, by path.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_slides import NO_MAP, deck, md, mindmaps, notebook  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
GATE = REPO / "scripts" / "checks" / "slides.py"
FIXTURE = REPO / "scripts" / "tests" / "fixtures" / "book"


def figure(title: str, y: list[float], note: str) -> str:
    data = [{"x": [1, 2], "y": y, "type": "scatter", "uid": "a1b2-777"}]
    layout = {"title": {"text": title}, "annotations": [{"text": note}],
              "template": {"layout": {"colorway": ["#636efa"], "font": {"size": 913}}}}
    return f'<div id="g"></div><script>Plotly.newPlot("g", {json.dumps(data)}, {json.dumps(layout)}, {{}})</script>'


def output(kind: str, value: str) -> dict:
    if kind == "stream":
        return {"output_type": "stream", "name": "stdout", "text": value}
    return {"output_type": "display_data", "metadata": {}, "data": {kind: value}}


def cell(source: str, *outputs: dict) -> dict:
    return {"cell_type": "code", "metadata": {}, "source": source, "outputs": list(outputs), "execution_count": 1}


CELLS = [
    md("# 1. Alpha\n\nThe chapter prose."),
    cell("s = 0.20\nprint(f'growth {g:.1f} percent')", output("stream", "growth 2.4 percent\nincome 1,408 dollars\n")),
    cell("table", output("text/html", "<table><tr><td>55.5</td></tr></table>")),
    md("### Fig. 1: The first figure"),
    cell("fig.show()", output("text/html", figure("Recovery takes 18 years", [123.4, 456.7], "half-life 35"))),
]


@pytest.fixture
def book(tmp_path):
    import shutil
    root = tmp_path / "book"
    shutil.copytree(FIXTURE, root)
    notebook(root / "notebooks" / "ch01-alpha.ipynb", CELLS)
    return root


def gate(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GATE), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=120)


def slide(root: Path, body: str) -> Path:
    return deck(root, body=body, front=NO_MAP)


def test_a_book_without_decks_or_links_prints_skip(book):
    r = gate(book)
    assert r.returncode == 0 and r.stdout.startswith("SKIP slides")


def test_a_deck_whose_numbers_the_notebook_holds_passes(book):
    slide(book, "Growth was 2.4 percent, and income 1408 dollars; the table says 55.5.\n\n"
                "Recovery takes 18 years, with a half-life of 35.\n\n"
                "::: {.notes}\nThe saving rate is 0.2 here.\n:::\n")
    r = gate(book)
    assert r.returncode == 0, r.stdout
    assert "slides: 1 deck(s), 0 problem(s)." in r.stdout


@pytest.mark.parametrize("body, number", [
    ("Growth was 7.7 percent.\n", "7.7"),                                   # in no output
    ("::: {.notes}\nTell them 9.9 percent.\n:::\n", "9.9"),                 # notes are read
    ("The highest point is 456.7.\n", "456.7"),                             # plotted data is not text
    ("The theme uses 913.\n", "913"),                                       # nor is the theme
    ("The id holds 777.\n", "777"),                                         # nor a random id
    ("[42]{.key} percent of output.\n", "42"),                              # a styled span is read
    ("The rate is `0.45`.\n", "0.45"),                                      # so is a code span
])
def test_a_number_the_notebook_does_not_hold_is_s3(book, body, number):
    slide(book, body)
    r = gate(book)
    assert r.returncode == 1
    assert f"S3 companions/slides/ch01/slides.qmd:" in r.stdout and f": {number} is not in notebooks/ch01-alpha.ipynb" in r.stdout


@pytest.mark.parametrize("body", [
    "Income was 1,408 dollars.\n",                                         # thousands separator
    "The saving rate is 0.20.\n",                                          # trailing zero
    "In 1960 and in the 1990s, as Fig. 3 and Chapter 12 show.\n",          # years and references
    "The rule is $y = k^{0.33}$ in math, which is not read.\n",            # math
    "Hsiang and Jina (2014, NBER Working Paper 20352) study 6,700 cyclones.\n",   # a cited line
    "## Sources {.sources}\n\n- Journal 84(4), pp. 772-793.\n",            # the Sources slide
])
def test_what_the_gate_does_not_count_as_an_untraced_number(book, body):
    slide(book, body)
    r = gate(book)
    assert r.returncode == 0, r.stdout


def test_the_sources_slide_ends_at_the_next_slide(book):
    slide(book, "## Sources {.sources}\n\n- Journal 84(4).\n\n## Next\n\nIt grew 84 percent.\n")
    r = gate(book)
    assert r.returncode == 1 and ": 84 is not in" in r.stdout


def test_a_code_block_is_s1_and_a_raw_block_is_not(book):
    slide(book, "```{=html}\n<p>raw</p>\n```\n\nText.\n\n```{python}\nx = 1\n```\n")
    r = gate(book)
    assert r.returncode == 1
    lines = [line for line in r.stdout.splitlines() if line.startswith("S1")]
    assert lines == ["S1 companions/slides/ch01/slides.qmd:13: a code block; a deck shows the live figures "
                     "of its notebook, and its code stays there"]


def test_a_problem_that_would_stop_stage_05_is_s2(book):
    slide(book, '<div class="live-plot" data-fig="fig7"></div>\n')
    r = gate(book)
    assert r.returncode == 1 and "S2 companions/slides/ch01/slides.qmd: it draws the plot fig7" in r.stdout


def test_a_deck_without_its_mind_map_is_s2_until_the_map_arrives(book):
    deck(book, body="Text.\n")
    assert "S2" in gate(book).stdout
    mindmaps(book, "ch01-alpha-v1.webp")
    assert gate(book).returncode == 0


def test_a_chapter_that_links_a_deck_it_lacks_is_s4(book):
    source = book / "src" / "ch01-alpha.qmd"
    source.write_text(source.read_text() + "\n[Slides]({{< book slides_url >}})\n")
    r = gate(book)
    assert r.returncode == 1
    assert "S4 src/ch01-alpha.qmd links its lecture deck, but there is no companions/slides/ch01/slides.qmd" in r.stdout
    slide(book, "Text.\n")
    assert gate(book).returncode == 0


def test_numbers_lists_every_number_with_where_the_notebook_holds_it(book):
    slide(book, "Growth was 2.4 percent and 55.5 in the table, 18 years in the figure, 0.2 in the code.\n\n"
                "Hsiang and Jina (2014) count 6,700.\n\nAnd 7.7.\n")
    r = gate(book, "--numbers", "ch01")
    assert r.returncode == 1
    out = r.stdout
    assert "2.4  cell 2 (printed)" in out and "55.5  cell 3 (printed table)" in out
    assert "18  cell 5 (figure text)" in out and "0.2  cell 2 (code)" in out
    assert "6700  cited" in out and "7.7  NOT FOUND" in out
    assert out.rstrip().endswith("6 number(s), 1 not found.")


@pytest.mark.parametrize("args", [("--loud",), ("--numbers",)])
def test_an_unknown_or_incomplete_option_is_a_usage_error(book, args):
    r = gate(book, *args)
    assert r.returncode == 2 and "usage:" in r.stderr


@pytest.mark.parametrize("body, problem", [
    ("Hover: 123 and 457. <!-- num: figure fig1 -->\n", None),             # data, rounded as shown
    ("Hover: 123.4 and 1.0. <!-- num: figure fig1 -->\n", None),           # x is data too
    ("Half-life 35. <!-- num: figure fig1 -->\n", None),                   # the text of the figure
    ("Hover: 2.4 percent. <!-- num: figure fig1 -->\n", None),             # printed elsewhere
    ("Hover: 123.5. <!-- num: figure fig1 -->\n", "123.5 is not in notebooks/ch01-alpha.ipynb, nor a value of fig1"),
    ("Hover: 913. <!-- num: figure fig1 -->\n", "913 is not in"),          # the theme is not data
    ("Hover: 123. <!-- num: figure fig4 -->\n", "it names the figure fig4, which notebooks/ch01-alpha.ipynb does not draw"),
])
def test_a_line_that_names_its_figure_may_quote_its_values(book, body, problem):
    slide(book, body)
    r = gate(book)
    if problem is None:
        assert r.returncode == 0, r.stdout
    else:
        assert r.returncode == 1 and problem in r.stdout


def test_numbers_shows_a_figure_value_as_found_in_its_figure(book):
    slide(book, "Hover: 457 and 999. <!-- num: figure fig1 -->\n")
    out = gate(book, "--numbers", "ch01").stdout
    assert "457  figure fig1" in out and "999  NOT FOUND" in out
