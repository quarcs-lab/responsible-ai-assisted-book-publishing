"""code/apps.py: the walk, the problems of a configuration, the page and its render (issue #31).

The notebook is made here: a few cells whose saved output holds a Plotly chart, as an
executed chapter keeps it. The render runs a stand-in for quarto, so no Quarto is needed.
"""
from __future__ import annotations

import json
import shutil
import stat
import sys
from pathlib import Path

import nbformat
import pytest

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "scripts" / "tests" / "fixtures" / "book"
sys.path.insert(0, str(REPO / "code"))
import apps as A  # noqa: E402
import book as B  # noqa: E402


def chart(div: str, slider: str | None = None) -> str:
    layout = {"title": {"text": div}}
    if slider:
        layout["sliders"] = [{"currentvalue": {"prefix": f"{slider} = "},
                              "steps": [{"label": "0.1"}, {"label": "0.2"}]}]
    return (f'<div id="{div}" class="plotly-graph-div"></div><script>window.PlotlyConfig = {{}};</script><script>Plotly.newPlot('
            f'"{div}", [{{"x": [1, 2], "y": [3, 4]}}], {json.dumps(layout)}, {{"responsive": true}})</script>')


def md(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text}


def code(source: str, html: str | None = None) -> dict:
    outputs = [{"output_type": "display_data", "metadata": {}, "data": {"text/html": [html]}}] if html else []
    return {"cell_type": "code", "metadata": {}, "source": source, "outputs": outputs, "execution_count": 1}


CELLS = [
    md("# 1. Alpha\n\nThe badges."),
    md("## 1.1 The data"),
    md("### Fig. 1: Income"),
    code("# @title Drawing code: Fig. 1, income\nfig.show()", chart("d1")),
    code("# @title Website version: Fig. 1 with a menu of countries\nfig.show()", chart("d1w")),
    md("**Sources.** Data: the income survey.\n\n*What to notice.* It rises."),
    md("## 1.2 Model overview\n\n$$\nk^* = s/d \\tag{3}\n$$"),
    md("### Fig. 2: The model"),
    code("# @title Website version: Fig. 2 with a slider for the rate\nfig.show()", chart("m1", "rate s")),
    md("**Source.** Adapted from a model; see equation (3)."),
    md("### Fig. 3: Capital across countries"),
    code("# @title Website version: Fig. 3 with a slider for the depreciation rate\nfig.show()",
         chart("h1", "depreciation rate d")),
    md("**Source.** Data: the world tables."),
    md("### Fig. 4: Prices"),
    code("# @title Drawing code: Fig. 4, prices\nfig.show()", chart("d2", "Starting year")),
    md("**Sources.** Data: the price survey."),
    code("print('no chart')"),
]

DATA = {"apps": [
    {"match": "# @title Website version: Fig. 1 ", "title": "Fig. 1: Income", "hint": "Pick a country."},
    {"match": "# @title Website version: Fig. 3 ", "title": "Fig. 3: Capital", "hint": "Move the slider."},
    {"match": "# @title Drawing code: Fig. 4", "title": "Fig. 4: Prices", "hint": "Move the slider."},
]}
MODEL = {"apps": [
    {"match": "# @title Website version: Fig. 2 ", "title": "Fig. 2: The model", "hint": "Move the slider.",
     "equations": ["k^* = s/d"], "where": "where $s$ is the rate.", "takeaway": "More saving, more capital."},
    {"match": "# @title Website version: Fig. 3 ", "title": "Fig. 3: The model's prediction", "hint": "Slide.",
     "equations": ["K/Y = s/d"], "takeaway": "The points slope up."},
]}


def notebook(path: Path, cells: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
            "book": {"executed_from": "abc"}}
    cells = [{**c, "id": f"c{k}"} for k, c in enumerate(cells)]
    path.write_text(json.dumps({"cells": cells, "metadata": meta, "nbformat": 4, "nbformat_minor": 5}))
    return path


def config(root: Path, kind: str, data, nn: str = "ch01") -> Path:
    path = root / "companions" / "apps" / A.FOLDER[kind] / f"{nn}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data))
    return path


@pytest.fixture
def book(tmp_path):
    root = tmp_path / "book"
    shutil.copytree(FIXTURE, root)
    notebook(root / "notebooks" / "ch01-alpha.ipynb", CELLS)
    return root


def load(root: Path) -> B.Book:
    return B.load(root / "book.yml", root=root)


def read(root: Path):
    return nbformat.read(root / "notebooks" / "ch01-alpha.ipynb", as_version=4)


def first_lines(found) -> list[str]:
    return [x[1].source.splitlines()[0] for x in found]


# --------------------------------------------------------------------------- the walk
def test_a_data_note_gives_its_website_versions_or_else_every_chart(book):
    assert first_lines(A.find_data_apps(read(book))) == [
        "# @title Website version: Fig. 1 with a menu of countries",
        "# @title Website version: Fig. 3 with a slider for the depreciation rate",
        "# @title Drawing code: Fig. 4, prices",
    ]


def test_a_source_note_marks_a_model_chart_and_a_data_note_a_data_chart(book):
    found = A.find_charts(read(book))
    assert [(x[1].source.split("\n")[0].split(":")[1].strip()[:6], x[3]) for x in found] == [
        ("Fig. 1", "data"), ("Fig. 1", "data"), ("Fig. 2", "model"), ("Fig. 3", "data"), ("Fig. 4", "data")]
    assert [x[0] for x in found] == ["1.1 The data", "1.1 The data", "1.2 Model overview",
                                     "1.2 Model overview", "1.2 Model overview"]


# --------------------------------------------------------------------------- a sound page
def test_sound_configurations_have_no_problem(book):
    for kind, data in (("data", DATA), ("model", MODEL)):
        assert A.problems(book, load(book), kind, config(book, kind, data)) == []


def test_the_data_page_holds_each_app_under_its_section_with_its_note(book):
    nb, n = A.page(book, load(book), "data", config(book, "data", DATA))
    text = [c.source for c in nb.cells]
    assert n == 3 and len(nb.cells) == 2 + 2 + 3 * 3
    assert text[2] == "## 1.1 The data" and text[3] == "### Fig. 1: Income\n\n*Pick a country.*"
    assert text[4] == "#| echo: false\n# Data App: Fig. 1: Income"
    assert text[5] == "**Sources.** Data: the income survey."          # the note's first paragraph only
    assert text[6] == "## 1.2 Model overview"
    assert "Back to Chapter 1: Alpha](../notebooks/ch01-alpha.html)" in text[1]
    assert "See also" not in text[1]                                    # no model configuration yet
    assert "".join(nb.cells[4].outputs[0]["data"]["text/html"]).count('id="d1w"') == 1
    assert [c.id for c in nb.cells] == [f"cell-{k:03d}" for k in range(len(nb.cells))]
    assert set(nb.metadata) == {"kernelspec"}                            # no freshness record


def test_the_model_page_adds_equations_a_takeaway_and_links_an_equation_number(book):
    config(book, "data", DATA)
    nb, n = A.page(book, load(book), "model", config(book, "model", MODEL))
    text = [c.source for c in nb.cells]
    assert n == 2
    assert "See also: [Chapter 1 Data Apps](ch01-data-apps.html)" in text[1]
    assert text[3] == ("### Fig. 2: The model\n\n*Move the slider.*\n\n$$\nk^* = s/d\n$$\n\n"
                       "where $s$ is the rate.")
    assert text[5] == "**Takeaway.** More saving, more capital."
    assert text[6] == ("**Source.** Adapted from a model; see [equation (3)](../notebooks/ch01-alpha.html"
                       "#model-overview) of the chapter.")
    assert text[9] == "**Takeaway.** The points slope up." and text[10] == "**Source.** Data: the world tables."


def test_the_front_matter_carries_the_site_format_relative_to_apps(book):
    nb, _ = A.page(book, load(book), "model", config(book, "model", MODEL))
    head = nb.cells[0].source
    assert head.startswith("---\ntitle: Chapter 1 Model Apps\nsubtitle: Alpha\necho: false\n")
    fmt = A.book_format(book)
    assert fmt["code-tools"] is False and fmt["grid"]["body-width"] == "990px"
    assert fmt["css"] == "../_includes/styles.css"
    assert A.BOOK_DATA not in json.dumps(fmt) and "../_includes/book-layout.html" in fmt["include-after-body"]


def test_a_rebuild_gives_the_same_bytes(book):
    path = config(book, "model", MODEL)
    one, two = A.files(book, load(book), "model", path), A.files(book, load(book), "model", path)
    assert one == two and "apps/ch01-model-apps.ipynb" in one and "_includes/styles.css" in one


# --------------------------------------------------------------------------- what stops a page
def drop(data: dict, k: int, key: str) -> dict:
    data = json.loads(json.dumps(data))
    del data["apps"][k][key]
    return data


def change(data: dict, k: int, key: str, value) -> dict:
    data = json.loads(json.dumps(data))
    data["apps"][k][key] = value
    return data


@pytest.mark.parametrize("kind, data, nn, expected", [
    ("data", DATA, "ch09", "ch09 is not a chapter or appendix of book.yml"),
    ("data", "{not json", "ch01", "ch01.json: not valid JSON"),
    ("data", {"apps": []}, "ch01", 'it must be {"apps": [...]}'),
    ("data", drop(DATA, 0, "hint"), "ch01", "'hint' must be a non-empty string"),
    ("data", change(DATA, 0, "colour", "red"), "ch01", "unknown keys ['colour']"),
    ("model", drop(MODEL, 0, "equations"), "ch01", "'equations' must be a list"),
    ("model", change(MODEL, 0, "equations", ["k \\tag{1}"]), "ch01", "equations carry no \\tag"),
    ("model", change(MODEL, 0, "where", ""), "ch01", "'where' must be a non-empty string"),
    ("data", {"apps": [change(DATA, 0, "match", "# @title Website version: Fig. ")["apps"][0], DATA["apps"][2]]},
     "ch01", "the entry '# @title Website version: Fig. ' matches more than one chart"),
    ("data", change(DATA, 1, "match", "# @title Website version: Fig. 1 "), "ch01", "matches 2 entries"),
    ("data", {"apps": DATA["apps"] + [{"match": "Fig. 9", "title": "t", "hint": "h"}]}, "ch01",
     "entries that match no chart: ['Fig. 9']"),
    ("model", {"apps": MODEL["apps"][1:]}, "ch01", "the model chart starting '# @title Website version: Fig. 2"),
])
def test_each_problem_of_a_configuration_is_named(book, kind, data, nn, expected):
    found = A.problems(book, load(book), kind, config(book, kind, data, nn))
    assert found and expected in found[0], found


def test_a_configuration_without_its_notebook_is_a_problem(book):
    (book / "notebooks" / "ch01-alpha.ipynb").unlink()
    found = A.problems(book, load(book), "data", config(book, "data", DATA))
    assert found == ["there is no executed notebook notebooks/ch01-alpha.ipynb to take its charts from"]


def test_a_notebook_without_a_data_chart_leaves_every_entry_unmatched(book):
    notebook(book / "notebooks" / "ch01-alpha.ipynb", CELLS[:2] + CELLS[6:10])
    found = A.problems(book, load(book), "data", config(book, "data", {"apps": [DATA["apps"][0]]}))
    assert found == ["entries that match no chart: ['# @title Website version: Fig. 1 ']"]


# --------------------------------------------------------------------------- the render
def fake_quarto(folder: Path, page: str, fail: bool = False) -> str:
    """A stand-in for quarto: it writes the page and its _files/ folder, as `quarto render` does."""
    script = folder / "quarto"
    stem = page[:-len(".ipynb")]
    body = ("import sys\nfrom pathlib import Path\n"
            + ("sys.exit('render error')\n" if fail else "")
            + f"assert sys.argv[1:] == ['render', {page!r}], sys.argv\n"
            + f"assert Path('_includes/styles.css').is_file()\n"
            + f"Path({stem + '.html'!r}).write_text('<html>' + Path({page!r}).read_text()[:20])\n"
            + f"Path({stem + '_files/libs'!r}).mkdir(parents=True)\n"
            + f"Path({stem + '_files/libs/quarto.js'!r}).write_text('js')\n"
            + "Path('.quarto').mkdir()\n")
    script.write_text(f"#!{sys.executable}\n{body}")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


def test_the_render_keeps_the_page_and_its_files_only(book, tmp_path):
    files = A.files(book, load(book), "data", config(book, "data", DATA))
    out = A.render(files, fake_quarto(tmp_path, "apps/ch01-data-apps.ipynb"))
    assert sorted(out) == ["apps/ch01-data-apps.html", "apps/ch01-data-apps_files/libs/quarto.js"]


def test_a_failed_render_is_an_error(book, tmp_path):
    files = A.files(book, load(book), "data", config(book, "data", DATA))
    with pytest.raises(RuntimeError, match="render error"):
        A.render(files, fake_quarto(tmp_path, "apps/ch01-data-apps.ipynb", fail=True))


# --------------------------------------------------------------------------- the listing
def test_the_listing_gives_matches_controls_hybrids_and_tagged_equations(book):
    data = "\n".join(A.listing("data", "ch01", read(book)))
    assert data.startswith("ch01: 3 data apps") and "match:    '# @title Drawing code: Fig. 4, prices'" in data
    assert "controls: slider 'depreciation rate d' (2 steps): 0.1, 0.2" in data
    model = "\n".join(A.listing("model", "ch01", read(book)))
    assert model.startswith("ch01: 1 model apps")
    assert "hybrid candidates (data charts with a slider that may be a model parameter): 1" in model
    assert "Website version: Fig. 3 with a slider for the depreciation rate" in model.split("hybrid")[1]
    assert "Fig. 4" not in model.split("hybrid")[1]                     # a year slider is not a parameter
    assert model.endswith("Model overview equations with a tag: 1\n  (3) k^* = s/d")


def test_the_command_line_names_its_usage(capsys):
    assert A.main(["list", "both", "1"]) == 2 and "usage: apps.py list {data|model}" in capsys.readouterr().err


# --------------------------------------------------------------------------- stages 05 and 06
import subprocess  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_assemble import with_notebooks  # noqa: E402

SITE = "https://example-org.github.io/fixture-site/"


def stage(root: Path, number: str, path_dir: Path | None = None) -> subprocess.CompletedProcess:
    name = {"05": "05_companions.py", "06": "06_assemble.py"}[number]
    env = None if path_dir is None else {"PATH": str(path_dir), "HOME": str(root)}
    return subprocess.run([sys.executable, str(REPO / "code" / name), "--root", str(root)],
                          capture_output=True, text=True, timeout=120, env=env)


@pytest.fixture
def bin_dir(tmp_path):
    """A stand-in for quarto that renders whatever page it is given."""
    folder = tmp_path / "bin"
    folder.mkdir()
    script = folder / "quarto"
    script.write_text(f"#!{sys.executable}\nimport sys\nfrom pathlib import Path\n"
                      "page = sys.argv[2]\nstem = page[:-len('.ipynb')]\n"
                      "Path(stem + '.html').write_text('<html>' + Path(page).read_text()[:20])\n"
                      "Path(stem + '_files/libs').mkdir(parents=True)\n"
                      "Path(stem + '_files/libs/quarto.js').write_text('js')\n")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return folder


def test_stage_05_renders_each_app_page_into_apps(book, bin_dir):
    config(book, "data", DATA)
    config(book, "model", MODEL)
    r = stage(book, "05", bin_dir)
    assert r.returncode == 0, r.stderr
    out = book / "build" / "companions" / "apps"
    assert sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()) == [
        "ch01-data-apps.html", "ch01-data-apps_files/libs/quarto.js",
        "ch01-model-apps.html", "ch01-model-apps_files/libs/quarto.js"]


def test_app_pages_without_quarto_on_path_stop_the_stage(book, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    config(book, "data", DATA)
    r = stage(book, "05", empty)
    assert r.returncode == 1 and "the book has app pages, and rendering them needs Quarto" in r.stderr
    assert not (book / "build" / "companions" / "apps").exists()


def test_a_configuration_with_a_problem_stops_every_companion(book, bin_dir):
    config(book, "data", change(DATA, 2, "match", "# @title Nothing"))
    r = stage(book, "05", bin_dir)
    assert r.returncode == 1 and "companions/apps/data_apps/ch01.json: " in r.stderr
    assert "nothing was written" in r.stderr


def test_stage_06_puts_the_pages_on_the_site_and_names_them_in_the_hub(book, bin_dir):
    with_notebooks(book)
    notebook(book / "notebooks" / "ch01-alpha.ipynb", CELLS)
    hub_page = book / "src" / "hub.qmd"
    hub_page.write_text(hub_page.read_text() + "\n## Apps\n\n{{< book apps >}}\n")
    config(book, "data", DATA)
    config(book, "model", MODEL)
    assert stage(book, "05", bin_dir).returncode == 0
    r = stage(book, "06")
    assert r.returncode == 0, r.stderr
    site, hub = book / "build" / "site", book / "build" / "hub"
    assert (site / "apps" / "ch01-model-apps.html").is_file()
    assert "  - apps/" in (site / "_quarto.yml").read_text()
    data, model = f"{SITE}apps/ch01-data-apps.html", f"{SITE}apps/ch01-model-apps.html"
    entries = [c for p in json.loads((hub / "ai" / "book.json").read_text())["parts"] for c in p["chapters"]]
    assert [(e.get("data_apps_url"), e.get("model_apps_url")) for e in entries] == [(data, model), (None, None)]
    assert f"; data apps {data}; model apps {model}" in (hub / "llms.txt").read_text()
    assert f"- Chapter 1. Alpha: [Data Apps]({data}), [Model Apps]({model})" in (hub / "index.qmd").read_text()


def test_the_apps_token_says_when_there_is_none(book, bin_dir):
    with_notebooks(book)
    hub_page = book / "src" / "hub.qmd"
    hub_page.write_text(hub_page.read_text() + "\n## Apps\n\n{{< book apps >}}\n")
    assert stage(book, "05", bin_dir).returncode == 0 and stage(book, "06").returncode == 0
    assert "No chapter has apps yet." in (book / "build" / "hub" / "index.qmd").read_text()


def test_the_tokens_point_where_stage_05_puts_the_pages(book):
    values = A.CH.tokens(load(book), "ch01-alpha")
    assert values["data_apps_url"] == f"{SITE}apps/ch01-data-apps.html" == SITE + A.page_name("data", "ch01")
    assert values["model_apps_url"] == f"{SITE}apps/ch01-model-apps.html" == SITE + A.page_name("model", "ch01")
