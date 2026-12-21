"""Stage 02: a chapter source becomes a notebook (code/notebook.py, code/chapters.py; issue #9).

The rules of the source format, one test each, then stage 02 run as a
subprocess on a copy of the fixture book under scripts/tests/fixtures/book/.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import nbformat
import pytest

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "scripts" / "tests" / "fixtures" / "book"
sys.path.insert(0, str(REPO / "code"))
import chapters as CH  # noqa: E402
import notebook as NB  # noqa: E402


def build(text, label="5", slug="ch05-x"):
    return NB.build(text, label, slug)


def sources(nb, kind=None):
    return [c.source for c in nb.cells if kind is None or c.cell_type == kind]


# ------------------------------------------------------------- the format ---
def test_cells_split_at_fences_and_cell_markers():
    nb = build("# T\n\nintro\n\n<!-- cell -->\n\nmore\n\n```{python}\nx = 1\n```\n\nafter\n")
    assert [c.cell_type for c in nb.cells] == ["markdown", "markdown", "code", "markdown"]
    assert [c.id for c in nb.cells] == ["m000", "m001", "c000", "m002"]


def test_a_new_paragraph_does_not_renumber_the_code_cells():
    before = build("# T\n\nintro\n\n```{python}\nx = 1\n```\n\n```{python}\ny = 2\n```\n")
    after = build("# T\n\nintro\n\n<!-- cell -->\n\nA new paragraph.\n\n```{python}\nx = 1\n```\n\n"
                  "Between.\n\n```{python}\ny = 2\n```\n")
    ids = [[c.id for c in nb.cells if c.cell_type == "code"] for nb in (before, after)]
    assert ids[0] == ids[1] == ["c000", "c001"]


def test_cell_options_move_to_metadata():
    nb = build("# T\n\n```{python}\n#| echo: false\n#| fig-height: 4\nx = 1\n```\n")
    cell = nb.cells[1]
    assert cell.source == "x = 1"
    assert cell.metadata["echo"] is False and cell.metadata["fig-height"] == 4


@pytest.mark.parametrize("kind", ["website", "helper", "folded", "drawing"])
def test_a_form_kind_needs_a_title_and_is_a_colab_form(kind):
    nb = build(f"# T\n\n```{{python}}\n#| kind: {kind}\n# @title Go\nx = 1\n```\n")
    assert nb.cells[1].metadata["cellView"] == "form" and nb.cells[1].metadata["tags"] == [kind]
    with pytest.raises(NB.BuildError, match="@title"):
        build(f"# T\n\n```{{python}}\n#| kind: {kind}\nx = 1\n```\n")


def test_a_widget_cell_hides_its_output_and_an_unknown_kind_fails():
    nb = build("# T\n\n```{python}\n#| kind: widget\nx = 1\n```\n")
    assert nb.cells[1].metadata["output"] is False and "cellView" not in nb.cells[1].metadata
    with pytest.raises(NB.BuildError, match="unknown"):
        build("# T\n\n```{python}\n#| kind: widgit\nx = 1\n```\n")


def test_headings_are_numbered_and_the_conventional_ones_are_not():
    text = ("# T\n\n## Learning goals\n\n### Not numbered\n\n## Model\n\n### Part\n\n"
            "### Fig. 2: a figure\n\n```text\n## not a heading\n```\n\n### Key numbers: x\n\n"
            "## Data\n\n### Again\n\n## Practice problems\n\n### Problem\n")
    lines = [line for line in sources(build(text))[0].split("\n") if line.startswith("#")]
    assert lines == ["# 5. T", "## Learning goals", "### Not numbered", "## 5.1 Model",
                     "### 5.1.1 Part", "### Fig. 2: a figure", "## not a heading",
                     "### Key numbers: x", "## 5.2 Data", "### 5.2.1 Again",
                     "## Practice problems", "### Problem"]


def test_numbering_is_idempotent():
    nb = build("# T\n\n## Model\n\n### Part\n")
    NB.number_headings(nb.cells, "5")
    assert nb.cells[0].source == "# 5. T\n\n## 5.1 Model\n\n### 5.1.1 Part"


def test_the_title_gets_the_chapter_number_or_must_carry_it():
    assert build("# Growth\n", "A", "appA-x").cells[0].source == "# A. Growth"
    assert build("# 5. Growth\n").cells[0].source == "# 5. Growth"
    with pytest.raises(NB.BuildError, match="says chapter 4"):
        build("# 4. Growth\n")
    with pytest.raises(NB.BuildError, match="no '# ' title"):
        build("## Only a section\n")


def test_front_matter_is_dropped_and_must_close():
    assert build("---\ntitle: x\n---\n# T\n").cells[0].source == "# 5. T"
    with pytest.raises(NB.BuildError, match="never closed"):
        build("---\ntitle: x\n# T\n")


def test_an_unclosed_fence_fails():
    with pytest.raises(NB.BuildError, match="never closed"):
        build("# T\n\n```{python}\nx = 1\n")


def test_a_heading_before_a_fold_box_is_collapsed_in_colab():
    nb = build("# T\n\n<!-- cell -->\n\n### Steps\n\n<!-- cell -->\n\n"
               "::: {.callout-note .book-fold title=\"x\"}\nbody\n:::\n")
    assert nb.metadata["colab"]["collapsed_sections"] == ["m001"]
    assert nb.cells[1].metadata["id"] == "m001"


def test_the_notebook_opens_in_colab_with_a_standard_kernel():
    nb = build("# T\n")
    assert nb.metadata["kernelspec"]["name"] == "python3"
    assert nb.metadata["book"] == {"slug": "ch05-x"}


# ----------------------------------------------------------------- tokens ---
def test_tokens_come_from_book_yml():
    book = CH.load(FIXTURE)
    tokens = CH.tokens(book, "ch01-alpha")
    assert tokens["data_url"] == "https://raw.githubusercontent.com/example-org/fixture-site/main/data/ch01/"
    assert tokens["colab_url"] == ("https://colab.research.google.com/github/example-org/fixture-site/"
                                   "blob/main/notebooks/ch01-alpha.ipynb")
    assert tokens["data_dir"] == "data/ch01" and tokens["chapter"] == "1"
    assert tokens["data_page_url"] == "https://github.com/example-org/fixture-site/blob/main/data/ch01/"


def test_fill_replaces_known_tokens_and_reports_unknown_ones():
    text, unknown = CH.fill('a {{< book data_dir >}} b {{<book  colab_url>}} c {{< book nope >}}',
                            {"data_dir": "data/ch01", "colab_url": "U"})
    assert text == "a data/ch01 b U c {{< book nope >}}" and unknown == ["nope"]


@pytest.mark.parametrize("slug, folder, label", [
    ("ch05-the-solow-model", "ch05", "5"), ("ch12-x", "ch12", "12"), ("appA-math-review", "appA", "A")])
def test_slug_parts(slug, folder, label):
    assert CH.parts(slug) == (folder, label)


def test_a_bad_slug_is_refused():
    with pytest.raises(ValueError):
        CH.parts("chapter-5")


# ------------------------------------------------- stage 02 on the fixture ---
@pytest.fixture
def book(tmp_path):
    root = tmp_path / "book"
    shutil.copytree(FIXTURE, root)
    return root


def stage(root, *args):
    return subprocess.run([sys.executable, str(REPO / "code" / "02_notebooks.py"), "--root", str(root), *args],
                          capture_output=True, text=True)


def test_stage_02_builds_every_chapter_of_the_fixture(book):
    r = stage(book)
    assert r.returncode == 0, r.stderr
    alpha = nbformat.read(book / "data/derived/notebooks/ch01-alpha.ipynb", as_version=4)
    beta = nbformat.read(book / "data/derived/notebooks/ch02-beta.ipynb", as_version=4)
    assert alpha.cells[0].source.startswith("# 1. Alpha")
    assert 'DATA_URL = "https://raw.githubusercontent.com/example-org/fixture-site/main/data/ch01/"' \
        in alpha.cells[3].source
    assert beta.metadata["colab"]["collapsed_sections"] == ["m002"]
    assert not (book / "notebooks").exists()          # stage 02 never writes the committed notebooks


def test_stage_02_reports_an_unknown_token_and_exits_1(book):
    src = book / "src" / "ch01-alpha.qmd"
    src.write_text(src.read_text().replace("book data_dir", "book data_folder"))
    r = stage(book, "ch01-alpha")
    assert r.returncode == 1 and "unknown token(s): data_folder" in r.stderr


def test_stage_02_refuses_a_chapter_outside_the_table_of_contents(book):
    r = stage(book, "ch09-missing")
    assert r.returncode == 1 and "not in the table of contents" in r.stderr


def test_a_rebuild_writes_the_same_bytes(book):
    stage(book)
    first = (book / "data/derived/notebooks/ch02-beta.ipynb").read_bytes()
    stage(book)
    assert (book / "data/derived/notebooks/ch02-beta.ipynb").read_bytes() == first
