"""scripts/checks/apps.py: the merge gate of the app pages (issue #31).

Each rule is planted in a copy of the fixture book, whose chapter ch01-alpha has the notebook
of test_apps.py: a data chart, a model chart with a slider, a hybrid and a chart drawn once.
The gate runs as CI runs it, by path.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_apps import CELLS, DATA, MODEL, book, change, code, config, md, notebook  # noqa: E402,F401

REPO = Path(__file__).resolve().parents[2]
GATE = REPO / "scripts" / "checks" / "apps.py"


def gate(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GATE), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=120)


def figure(div: str, y: list[float], title: str) -> str:
    """A saved Plotly chart whose data holds `y` and whose title is `title`."""
    data = [{"x": [1, 2], "y": y, "type": "scatter", "uid": "a1b2-777"}]
    layout = {"title": {"text": title}, "template": {"layout": {"font": {"size": 913}}}}
    return (f'<div id="{div}" class="plotly-graph-div"></div><script>Plotly.newPlot("{div}", '
            f'{json.dumps(data)}, {json.dumps(layout)}, {{}})</script>')


# A model chart whose data holds 0.4137 and 2.25, whose title shows 8.00, and a printed 0.35.
NUMBERS = [
    md("# 1. Alpha"),
    md("## 1.1 The model"),
    md("### Fig. 1: The steady state"),
    code("# @title Website version: Fig. 1 with a slider\nfig.show()", figure("m1", [0.4137, 2.25], "k* = 8.00")),
    md("**Source.** Adapted from a model."),
    {"cell_type": "code", "metadata": {}, "execution_count": 1, "source": "print(rate)",
     "outputs": [{"output_type": "stream", "name": "stdout", "text": "rate = 0.35\n"}]},
]
ENTRY = {"match": "# @title Website version: Fig. 1 ", "title": "Fig. 1: The steady state", "hint": "Slide.",
         "equations": ["k^* = s/d"], "takeaway": "TEXT"}


def with_takeaway(root: Path, text: str, **more) -> Path:
    notebook(root / "notebooks" / "ch01-alpha.ipynb", NUMBERS)
    return config(root, "model", {"apps": [{**ENTRY, "takeaway": text, **more}]})


def test_the_sound_configurations_pass(book):
    config(book, "data", DATA)
    config(book, "model", MODEL)
    r = gate(book)
    assert r.returncode == 0, r.stdout
    assert r.stdout.strip() == "apps: 2 configuration(s), 0 problem(s)."


def test_a_book_with_no_app_page_skips(book):
    r = gate(book)
    assert r.returncode == 0 and r.stdout.startswith("SKIP apps")


def test_a1_a_configuration_stage_05_would_refuse(book):
    config(book, "data", change(DATA, 0, "hint", ""))
    r = gate(book)
    assert r.returncode == 1
    assert ("A1 companions/apps/data_apps/ch01.json: the entry '# @title Website version: Fig. 1 ': "
            "'hint' must be a non-empty string") in r.stdout


@pytest.mark.parametrize("text", [
    "A rate of 0.35 is printed.",                  # printed by the notebook
    "The title reads 8.00, and 8 is the same.",    # the text of the chart
    "The curve ends at 2.25.",                     # a value of its chart
    "The rate is about 0.41.",                     # a value of its chart, rounded as written
    "As Solow (1956) showed, 77 percent.",         # a cited line is not read
    "The rate $\\bar{s} = 0.77$ is math.",         # math is not read
    "Chapter 3 and equation (12) of Fig. 2.",     # references and equation numbers
])
def test_a2_a_number_the_notebook_or_its_chart_holds_passes(book, text):
    with_takeaway(book, text)
    r = gate(book)
    assert r.returncode == 0, r.stdout


@pytest.mark.parametrize("field, text, number", [
    ("takeaway", "Capital rises by 37 percent.", "37"),
    ("takeaway", "The rate is about 0.42.", "0.42"),        # 0.4137 rounds to 0.41, not 0.42
    ("hint", "Move it to 1.5.", "1.5"),
    ("where", "where $s$ is 0.6 of output.", "0.6"),
    ("title", "Fig. 1: A rate of 64 percent", "64"),
])
def test_a2_a_number_neither_holds_is_named(book, field, text, number):
    with_takeaway(book, "No number.", **{field: text})
    r = gate(book)
    assert r.returncode == 1
    title = text if field == "title" else ENTRY["title"]
    assert (f"A2 companions/apps/model_apps/ch01.json: the {field} of {title!r} shows {number}, which is not "
            "in notebooks/ch01-alpha.ipynb, nor a value of its chart") in r.stdout


def test_a3_a_chapter_that_links_a_page_without_its_configuration(book):
    source = book / "src" / "ch01-alpha.qmd"
    source.write_text(source.read_text() + "\n[Apps]({{< book model_apps_url >}})\n")
    r = gate(book)
    assert r.returncode == 1
    assert ("A3 src/ch01-alpha.qmd links its Model Apps page, but there is no "
            "companions/apps/model_apps/ch01.json") in r.stdout
    config(book, "model", MODEL)
    assert gate(book).returncode == 0


def test_the_listing_names_its_chart_first_and_every_other_place(book):
    with_takeaway(book, "It ends at 2.25, prints 0.35 and reads 37.")
    r = gate(book, "--numbers", "ch01")
    rows = r.stdout.splitlines()
    assert rows[0].endswith("2.25  its chart") and rows[1].endswith("0.35  cell 6 (printed)")
    assert rows[2].endswith("37  NOT FOUND") and rows[3] == "3 number(s), 1 not found."
    assert r.returncode == 1


def test_the_listing_of_a_chapter_without_a_page_is_an_error(book):
    r = gate(book, "--numbers", "ch01")
    assert r.returncode == 1 and "no app configuration for ch01" in r.stderr


def test_an_unknown_option_is_a_usage_error(book):
    r = gate(book, "--fix", "x")
    assert r.returncode == 2 and "usage: python scripts/checks/apps.py" in r.stderr
