"""The notebook gate and the copyright guard (issue #11), on a copy of the fixture book.

Notebooks are written here as stage 03 would write them, so no test needs a
kernel: the gates read committed notebooks and never execute one.
"""
from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

import nbformat
import pytest

REPO = Path(__file__).resolve().parents[2]
CHECKS = REPO / "scripts" / "checks"
FIXTURE = REPO / "scripts" / "tests" / "fixtures" / "book"
sys.path.insert(0, str(REPO / "code"))
import chapters as CH  # noqa: E402
import freshness as F  # noqa: E402

SLUGS = ("ch01-alpha", "ch02-beta")
GUARD = ("\ncompanion_guard:\n  enabled: true\n  source: \"Jones (2024)\"\n"
         "  source_url: \"https://example.org/jones\"\n")


def load(name):
    spec = importlib.util.spec_from_file_location(f"gate_{name}", CHECKS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NBG = load("notebooks")
SN = load("source_notes")
TO = load("text_overlap")


@pytest.fixture
def book(tmp_path):
    root = tmp_path / "book"
    shutil.copytree(FIXTURE, root)
    return root


@pytest.fixture
def guarded(book):
    with open(book / "book.yml", "a") as fh:
        fh.write(GUARD)
    return book


def chart(cell_id="fig"):
    cell = nbformat.v4.new_code_cell("figure()")
    cell.id = cell_id
    cell.outputs = [nbformat.v4.new_output("display_data", data={
        "application/vnd.plotly.v1+json": {"data": []}, "text/plain": "Figure"})]
    return cell


def executed(root: Path, slug: str, cells=None):
    """Write notebooks/<slug>.ipynb with a fresh record, as stage 03 would: the
    notebook its source builds to, or the given cells (which rule F then names)."""
    nb = CH.build(root, CH.load(root), slug)
    if cells is not None:
        nb.cells = cells
    for n, cell in enumerate((c for c in nb.cells if c.cell_type == "code"), 1):
        cell.execution_count = n
    nb.metadata["book"] = {"slug": slug, "freshness": F.record(root, CH.load(root), slug)}
    path = CH.notebook(root, slug)
    path.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(nb, path)
    return path


def gate(module, root, capsys, *args):
    rc = module.main(["--root", str(root), *args])
    return rc, capsys.readouterr().out


# --------------------------------------------------------------- notebooks ---
def test_notebook_gate_skips_a_book_without_chapters(tmp_path, capsys):
    root = tmp_path / "empty"
    shutil.copytree(FIXTURE, root)
    text = (root / "book.yml").read_text()
    (root / "book.yml").write_text(text.replace(
        "    - title: \"Part I\"\n      chapters: [ch01-alpha, ch02-beta]\n", "").replace(
        "  parts:\n", "  parts: []\n"))
    rc, out = gate(NBG, root, capsys)
    assert rc == 0 and "SKIP notebooks" in out


def test_notebook_gate_names_a_missing_notebook(book, capsys):
    executed(book, "ch01-alpha")
    rc, out = gate(NBG, book, capsys)
    assert rc == 1 and "A ch02-beta" in out and "ch01-alpha" not in out


def test_fresh_clean_notebooks_pass(book, capsys):
    for slug in SLUGS:
        executed(book, slug)
    rc, out = gate(NBG, book, capsys)
    assert rc == 0 and "2 chapter(s), every notebook executed, clean and fresh" in out


def test_a_data_edit_makes_a_notebook_stale(book, capsys):
    for slug in SLUGS:
        executed(book, slug)
    with open(book / "data" / "ch01" / "values.csv", "a") as fh:
        fh.write("2023,9\n")
    rc, out = gate(NBG, book, capsys)
    assert rc == 1 and "D ch01-alpha: stale, data/ch01/values.csv changed" in out


@pytest.mark.parametrize("path", ["/Users/someone/book/data.csv", "/home/runner/work/x.csv",
                                  "C:\\Users\\someone\\book"])
def test_any_home_folder_in_an_output_is_named(book, capsys, path):
    cell = nbformat.v4.new_code_cell("print(path)")
    cell.id = "leak"
    cell.outputs = [nbformat.v4.new_output("stream", name="stdout", text=f"{path}\n")]
    executed(book, "ch01-alpha", [cell])
    executed(book, "ch02-beta")
    rc, out = gate(NBG, book, capsys)
    assert rc == 1 and "C ch01-alpha: cell leak prints a home folder" in out


def test_an_error_output_and_an_orphan_are_named(book, capsys):
    cell = nbformat.v4.new_code_cell("1/0")
    cell.outputs = [nbformat.v4.new_output("error", ename="ZeroDivisionError", evalue="", traceback=[])]
    executed(book, "ch01-alpha", [cell])
    executed(book, "ch02-beta")
    shutil.copy(CH.notebook(book, "ch02-beta"), book / "notebooks" / "ch09-old.ipynb")
    rc, out = gate(NBG, book, capsys)
    assert rc == 1 and "ends in ZeroDivisionError" in out and "E notebooks/ch09-old.ipynb" in out


def test_notebook_gate_refuses_an_unknown_argument():
    assert NBG.main(["--strict"]) == 2


# ------------------------------------------------------------ source notes ---
def note(text):
    return nbformat.v4.new_markdown_cell(text)


GOOD = "**Source:** Adapted from Fig. 5.2 of [Jones (2024)](https://example.org/jones)."


def test_source_notes_skip_when_the_guard_is_off(book, capsys):
    rc, out = gate(SN, book, capsys)
    assert rc == 0 and "SKIP source notes" in out


def test_a_credited_figure_passes(guarded, capsys):
    executed(guarded, "ch01-alpha", [note("Intro."), chart(), note(GOOD)])
    rc, out = gate(SN, guarded, capsys)
    assert rc == 0 and "1 notebook(s), 0 problem(s)" in out


@pytest.mark.parametrize("after,rule", [
    ([], "S1"),
    ([note("The chart shows growth.")], "S1"),
    ([note("**Source:** our own drawing, see https://example.org/jones.")], "S2"),
    ([note("**Source:** Adapted from Jones (2024).")], "S3"),
])
def test_each_note_rule_is_named(guarded, capsys, after, rule):
    executed(guarded, "ch01-alpha", [chart("c1"), *after])
    rc, out = gate(SN, guarded, capsys)
    assert rc == 1 and f"cell c1: {rule} " in out


def test_widget_and_website_cells_are_one_figure(guarded, capsys):
    widget = nbformat.v4.new_code_cell("interact(...)")
    widget.metadata["tags"] = ["widget"]
    website = nbformat.v4.new_code_cell("figure(0.5)")
    website.metadata["tags"] = ["website"]
    executed(guarded, "ch01-alpha", [widget, website, note(GOOD)])
    assert gate(SN, guarded, capsys)[0] == 0


def test_code_without_a_chart_needs_no_note(guarded, capsys):
    executed(guarded, "ch01-alpha", [nbformat.v4.new_code_cell("a = 1"), note("Next.")])
    assert gate(SN, guarded, capsys)[0] == 0


# ------------------------------------------------------------ text overlap ---
SOURCE_TEXT = ("In the long run the economy settles at a steady state where investment "
               "exactly offsets the capital that wears out each year, and growth stops.")


def overlap(root, capsys, chapter_text, *args):
    (root / "src" / "ch01-alpha.qmd").write_text(chapter_text)
    return gate(TO, root, capsys, *args)


def test_overlap_skips_when_the_guard_is_off(book, capsys):
    rc, out = gate(TO, book, capsys)
    assert rc == 0 and "SKIP text overlap (companion_guard is off" in out


def test_overlap_skips_without_a_vault(guarded, capsys):
    rc, out = gate(TO, guarded, capsys)
    assert rc == 0 and "SKIP text overlap (vault/ holds no source text" in out


def test_a_copied_run_is_t1(guarded, capsys):
    (guarded / "vault").mkdir()
    (guarded / "vault" / "ch01-alpha.txt").write_text(SOURCE_TEXT)
    copied = ("# Alpha\n\nWe find that the economy settles at a steady state where "
              "investment exactly offsets the capital that wears out, as before.\n")
    rc, out = overlap(guarded, capsys, copied)
    assert rc == 1 and ("src/ch01-alpha.qmd: T1 (16 words) the economy settles at a steady "
                        "state where investment exactly offsets the capital that wears out") in out
    assert "no source text for ch02-beta" in out


def test_own_words_and_a_quotation_pass(guarded, capsys):
    (guarded / "vault").mkdir()
    (guarded / "vault" / "ch01-alpha.txt").write_text(SOURCE_TEXT)
    own = ("# Alpha\n\nCapital stops growing once new tools only replace worn ones.\n\n"
           "Jones puts it this way: \"the economy settles at a steady state where investment "
           "exactly offsets the capital that wears out each year\" [@jones2024].\n\n"
           "> In the long run the economy settles at a steady state where investment exactly "
           "offsets the capital.\n")
    assert overlap(guarded, capsys, own)[0] == 0


def test_min_sets_the_run_length(guarded, capsys):
    (guarded / "vault").mkdir()
    (guarded / "vault" / "ch01-alpha.txt").write_text(SOURCE_TEXT)
    text = "# Alpha\n\nAt a steady state where investment exactly offsets capital.\n"
    assert overlap(guarded, capsys, text)[0] == 0
    assert overlap(guarded, capsys, text, "--min", "5")[0] == 1


def test_overlap_refuses_a_bad_argument():
    assert TO.main(["--min"]) == 2 and TO.main(["--min", "x"]) == 2 and TO.main(["--x"]) == 2
