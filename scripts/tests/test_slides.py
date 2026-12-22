"""code/slides.py: the live figures of a deck, its files, its problems and its render (issue #29).

The notebooks are made here: a few cells whose saved output holds a Plotly.newPlot call,
as an executed chapter keeps it. The render runs a stand-in for quarto, so no Quarto is needed.
"""
from __future__ import annotations

import json
import shutil
import stat
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "scripts" / "tests" / "fixtures" / "book"
sys.path.insert(0, str(REPO / "code"))
import book as B  # noqa: E402
import slides as S  # noqa: E402


def plotly_html(div: str, color: str = "#000080", kind: str = "scattergl", frames: bool = False) -> str:
    data = [{"x": [1, 2], "y": [3, 4], "type": kind, "line": {"color": color}}]
    layout = {"title": {"text": f"Plot {div}"}, "template": {"layout": {}}, "width": 600}
    html = f'<div id="{div}"></div><script>Plotly.newPlot("{div}", {json.dumps(data)}, {json.dumps(layout)}, {{"responsive": true}})'
    if frames:
        html += f'.then(function(){{Plotly.addFrames(\'{div}\', [{{"name": "f1", "data": []}}]);}})'
    return html + "</script>"


def md(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text}


def code(html: str | None, tags=(), source: str = "fig.show()") -> dict:
    outputs = [{"output_type": "display_data", "metadata": {}, "data": {"text/html": [html]}}] if html else []
    return {"cell_type": "code", "metadata": {"tags": list(tags)}, "source": source,
            "outputs": outputs, "execution_count": 1}


def notebook(path: Path, cells: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"cells": cells, "metadata": {}, "nbformat": 4, "nbformat_minor": 5}))
    return path


CELLS = [
    md("# 1. Alpha"),
    code(plotly_html("early")),                                   # before any figure: not a plot
    md("### Fig. 1: The first figure\n\nText."),
    code(plotly_html("a"), tags=["website"], source="# @title Live version\nfig.show()"),
    code(plotly_html("b", kind="scatter", frames=True)),
    md("**Source:** Adapted from a model of the chapter."),
    md("### Fig. 2: The second figure"),
    code(None, tags=["widget"]),                                  # a widget saves no output
    code(plotly_html("c", color="#ff0000")),
    md("**Source:** Data from somewhere."),
]


@pytest.fixture
def book(tmp_path):
    root = tmp_path / "book"
    shutil.copytree(FIXTURE, root)
    notebook(root / "notebooks" / "ch01-alpha.ipynb", CELLS)
    return root


def load(root: Path) -> B.Book:
    return B.load(root / "book.yml", root=root)


def deck(root: Path, body: str = '<script src="plots/fig1.js"></script>\n<div class="live-plot" data-fig="fig1"></div>\n',
         front: str = 'title: "1. Alpha"\nvisual-summary: "figures/mindmap.webp"\n', nn: str = "ch01") -> Path:
    path = root / "companions" / "slides" / nn / "slides.qmd"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{front}---\n\n## A slide\n\n{body}")
    return path


def mindmaps(root: Path, *names: str) -> None:
    folder = root / "companions" / "mindmaps"
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).write_bytes(name.encode())


# --------------------------------------------------------------------------- the notebook walk
def test_the_walk_names_each_plot_by_its_figure_in_notebook_order(book):
    rows = S.collect(book / "notebooks" / "ch01-alpha.ipynb")
    assert [r["id"] for r in rows] == ["fig1", "fig1b", "fig2"]
    assert [r["website"] for r in rows] == [True, False, False]
    assert [r["kind"] for r in rows] == ["model", "model", "data"]
    assert rows[0]["cell_title"] == "Live version" and rows[0]["heading"] == "The first figure"
    assert rows[1]["has_frames"] and rows[0]["plot_title"] == "Plot a"
    assert rows[2]["source_note"] == "**Source:** Data from somewhere."


def test_an_appendix_numbers_every_plot_in_order(book):
    rows = S.collect(book / "notebooks" / "ch01-alpha.ipynb", appendix=True)
    assert [r["id"] for r in rows] == ["plot1", "plot2", "plot3", "plot4"]


def test_the_restyle_makes_a_plot_readable_on_the_dark_canvas(book):
    fig = S.restyle(S.collect(book / "notebooks" / "ch01-alpha.ipynb")[0]["_fig"])
    trace, layout = fig["data"][0], fig["layout"]
    assert trace["type"] == "scatter"                        # no WebGL inside reveal.js
    rgb, _ = S._parse_color(trace["line"]["color"])
    assert S.contrast(rgb) >= S.MIN_CONTRAST                 # navy is lightened
    assert layout["paper_bgcolor"] == layout["plot_bgcolor"] == "rgba(0,0,0,0)"
    assert "template" not in layout and "width" not in layout and layout["autosize"] is True
    assert fig["config"]["displaylogo"] is False


def test_the_plot_files_are_scripts_and_a_manifest(book):
    files = S.plot_files(S.collect(book / "notebooks" / "ch01-alpha.ipynb"))
    assert sorted(files) == ["plots/fig1.js", "plots/fig1b.js", "plots/fig2.js", "plots/manifest.json"]
    js = files["plots/fig1.js"].decode()
    assert js.startswith("window.DECK_PLOTS = window.DECK_PLOTS || {};\nwindow.DECK_PLOTS[\"fig1\"] = {")
    assert '"frames"' in files["plots/fig1b.js"].decode()
    manifest = json.loads(files["plots/manifest.json"])
    assert [r["id"] for r in manifest] == ["fig1", "fig1b", "fig2"] and "_fig" not in manifest[0]


# --------------------------------------------------------------------------- decks
def test_the_newest_mind_map_of_the_chapter_is_chosen(book):
    assert S.mindmap(book, "ch01-alpha") is None
    mindmaps(book, "ch01-alpha-v1.webp", "ch01-alpha-v10.webp", "ch01-alpha-v2.webp",
             "ch01-alpha-v3.png", "ch01-alphabet-v9.webp", "ch02-beta-v4.webp")
    assert S.mindmap(book, "ch01-alpha").name == "ch01-alpha-v10.webp"


def test_a_sound_deck_has_no_problem_and_gets_every_file(book):
    mindmaps(book, "ch01-alpha-v2.webp")
    path = deck(book)
    assert S.decks(book) == [path]
    assert S.problems(book, load(book), path) == []
    files = S.files(book, load(book), path)
    assert set(S.ASSET_FILES) <= set(files) and "slides.qmd" in files and "plots/fig1b.js" in files
    assert files[S.MINDMAP] == b"ch01-alpha-v2.webp"


def test_a_deck_without_a_mind_map_gets_none(book):
    path = deck(book, front='title: "1. Alpha"\n')
    assert S.problems(book, load(book), path) == []
    assert S.MINDMAP not in S.files(book, load(book), path)


NO_MAP = 'title: "1. Alpha"\n'


@pytest.mark.parametrize("plant, expected", [
    (lambda root: deck(root, nn="ch09"), "ch09 is not a chapter or appendix of book.yml"),
    (lambda root: (root / "notebooks" / "ch01-alpha.ipynb").unlink() or deck(root), "no executed notebook"),
    (lambda root: deck(root, body='<div class="live-plot" data-fig="fig7"></div>\n', front=NO_MAP), "draws the plot fig7"),
    (lambda root: deck(root, body='<script src="plots/fig2c.js"></script>\n', front=NO_MAP), "draws the plot fig2c"),
    (lambda root: deck(root), "there is no companions/mindmaps/ch01-alpha-v<K>.webp"),
    (lambda root: deck(root, front="title: [unclosed\n"), "not valid YAML"),
])
def test_each_problem_of_a_deck_is_named(book, plant, expected):
    path = plant(book)
    found = S.problems(book, load(book), path)
    assert len(found) == 1 and expected in found[0], found


# --------------------------------------------------------------------------- the render
def fake_quarto(folder: Path, fail: bool = False) -> str:
    """A stand-in for quarto: it writes index.html and slides_files/, as `quarto render` does."""
    script = folder / "quarto"
    body = ("import sys\nfrom pathlib import Path\n"
            + ("sys.exit('render error')\n" if fail else "")
            + "assert sys.argv[1:] == ['render', 'slides.qmd'], sys.argv\n"
            "Path('index.html').write_text('<section>' + Path('slides.qmd').read_text()[:20])\n"
            "Path('slides_files/libs').mkdir(parents=True)\n"
            "Path('slides_files/libs/reveal.css').write_text('css')\n"
            "Path('.quarto').mkdir()\n")
    script.write_text(f"#!{sys.executable}\n{body}")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


def test_the_render_keeps_only_what_the_site_needs(book, tmp_path):
    mindmaps(book, "ch01-alpha-v2.webp")
    out = S.render(S.files(book, load(book), deck(book)), fake_quarto(tmp_path))
    assert sorted(out) == ["figures/mindmap.webp", "index.html", "plots/fig1.js", "plots/fig1b.js",
                           "plots/fig2.js", "plots/manifest.json", "slides_files/libs/reveal.css"]


def test_a_failed_render_is_an_error(book, tmp_path):
    with pytest.raises(RuntimeError, match="render error"):
        S.render(S.files(book, load(book), deck(book, front='title: "1. Alpha"\n')), fake_quarto(tmp_path, fail=True))
