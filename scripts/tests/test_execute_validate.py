"""Stages 03 and 04 and the freshness record (code/03_execute.py, 04_validate.py,
freshness.py; issue #9).

The freshness and validation rules run on notebooks written here, so they run
in CI. The last tests execute the fixture book on the Colab-pinned kernel and
skip where .venv-nb/ is not built, which is every CI machine.
"""
from __future__ import annotations

import importlib.util
import json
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
import freshness as F  # noqa: E402

VALIDATE = REPO / "code" / "04_validate.py"
spec = importlib.util.spec_from_file_location("validate_under_test", VALIDATE)   # a name may not start with a digit
V = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = V
spec.loader.exec_module(V)

HAS_KERNEL = (REPO / ".venv-nb" / "bin" / "python").exists()
needs_kernel = pytest.mark.skipif(not HAS_KERNEL, reason=".venv-nb/ is not built here (CI never builds it)")


@pytest.fixture
def book(tmp_path):
    root = tmp_path / "book"
    shutil.copytree(FIXTURE, root)
    return root


def executed(root: Path, slug: str, outputs=None, counts=None):
    """Write notebooks/<slug>.ipynb as stage 03 would, without a kernel: the
    notebook its source builds to, every code cell numbered in order unless
    `counts` sets the first ones, and `outputs` on the last code cell."""
    book = CH.load(root)
    nb = CH.build(root, book, slug)
    code = [c for c in nb.cells if c.cell_type == "code"]
    numbers = list(counts or []) + list(range(len(counts or []) + 1, len(code) + 1))
    for cell, n in zip(code, numbers):
        cell.execution_count = n
    code[-1].outputs = outputs if outputs is not None else [
        nbformat.v4.new_output("execute_result", data={"text/plain": "1"},
                               execution_count=code[-1].execution_count)]
    nb.metadata["book"] = {"slug": slug, "freshness": F.record(root, book, slug)}
    path = CH.notebook(root, slug)
    path.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(nb, path)
    return path


def both(root):
    for slug in ("ch01-alpha", "ch02-beta"):
        executed(root, slug)


# ---------------------------------------------------------- freshness ---
def test_a_fresh_record_has_no_reason(book):
    both(book)
    nb = nbformat.read(CH.notebook(book, "ch01-alpha"), as_version=4)
    assert F.stale(book, CH.load(book), "ch01-alpha", nb) == []


@pytest.mark.parametrize("change, reason", [
    (lambda r: (r / "src/ch01-alpha.qmd").write_text("# changed\n"), "src/ch01-alpha.qmd changed"),
    (lambda r: (r / "data/ch01/values.csv").write_text("year,value\n"), "data/ch01/values.csv changed"),
    (lambda r: (r / "data/ch01/extra.csv").write_text("x\n"), "data/ch01/extra.csv is new"),
    (lambda r: (r / "data/ch01/values.csv").unlink(), "data/ch01/values.csv was removed"),
    (lambda r: (r / "book.yml").write_text((r / "book.yml").read_text().replace(
        "example-org/fixture-site", "example-org/renamed-site")), "tokens use changed"),
])
def test_each_change_is_named(book, change, reason):
    both(book)
    change(book)
    nb = nbformat.read(CH.notebook(book, "ch01-alpha"), as_version=4)
    assert any(reason in r for r in F.stale(book, CH.load(book), "ch01-alpha", nb))


def test_a_readme_or_the_book_title_does_not_make_a_notebook_stale(book):
    both(book)
    (book / "data/ch01/README.md").write_text("# rewritten\n")
    (book / "book.yml").write_text((book / "book.yml").read_text().replace("Fixture Book", "Renamed"))
    nb = nbformat.read(CH.notebook(book, "ch01-alpha"), as_version=4)
    assert F.stale(book, CH.load(book), "ch01-alpha", nb) == []


def test_the_lock_and_the_tools_are_part_of_the_record(book, tmp_path):
    fake = tmp_path / "repo"
    for rel in [str(F.LOCK), *F.TOOLS]:
        (fake / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, fake / rel)
    nb = {"metadata": {"book": {"freshness": F.record(book, CH.load(book), "ch01-alpha", fake)}}}
    assert F.stale(book, CH.load(book), "ch01-alpha", nb, fake) == []
    (fake / F.LOCK).write_text("other\n")
    (fake / "code/notebook.py").write_text("# other\n")
    reasons = F.stale(book, CH.load(book), "ch01-alpha", nb, fake)
    assert any("requirements-notebook.txt changed" in r for r in reasons)
    assert any("pipeline code" in r for r in reasons)


def test_no_record_key_looks_like_a_credential(book):
    """The record is committed in every notebook, and gitleaks scans every commit.
    Its generic-api-key rule reads a key named like a credential, holding a long
    hex value, as a leak, which failed CI when the record had a "tokens" key."""
    record = F.record(book, CH.load(book), "ch01-alpha")
    keywords = ("access", "auth", "api", "credential", "creds", "key", "passw", "secret", "token")
    assert not [k for k in record if any(w in k.lower() for w in keywords)]


def test_a_notebook_without_a_record_is_stale(book):
    assert "no freshness record" in F.stale(book, CH.load(book), "ch01-alpha", {"metadata": {}})[0]


# ---------------------------------------------------------- validation ---
def test_a_clean_book_validates(book):
    both(book)
    assert V.validate(book, home="/home/nobody") == []


def test_a_missing_notebook_is_named(book):
    executed(book, "ch01-alpha")
    assert V.validate(book, home="") == [
        "A ch02-beta: notebooks/ch02-beta.ipynb does not exist; run code/run_all.py"]


@pytest.mark.parametrize("kwargs, code", [
    ({"counts": [1, None]}, "B ch01-alpha: 1 code cell(s) never ran"),
    ({"counts": [2, 1]}, "B ch01-alpha: the cells ran out of order"),
    ({"outputs": [nbformat.v4.new_output("error", ename="KeyError", evalue="x", traceback=[])]},
     "B ch01-alpha: cell"),
    ({"outputs": [nbformat.v4.new_output("stream", name="stdout", text="/home/someone/book/x.csv\n")]},
     "C ch01-alpha: cell"),
])
def test_each_execution_failure_is_named(book, kwargs, code):
    executed(book, "ch01-alpha", **kwargs)
    executed(book, "ch02-beta")
    problems = V.validate(book, home="/home/someone")
    assert any(p.startswith(code) for p in problems), problems


def test_a_hand_edited_notebook_is_named(book):
    both(book)
    path = CH.notebook(book, "ch01-alpha")
    nb = nbformat.read(path, as_version=4)
    nb.cells[0].source += "\n\nA sentence typed into the notebook."
    nbformat.write(nb, path)
    assert V.validate(book, home="") == ["F ch01-alpha: cell 1 (m000) is not what its source builds"]


def test_a_notebook_with_a_cell_more_or_less_is_named(book):
    both(book)
    path = CH.notebook(book, "ch02-beta")
    nb = nbformat.read(path, as_version=4)
    nb.cells.append(nbformat.v4.new_markdown_cell("An extra cell."))
    nbformat.write(nb, path)
    assert any(p.startswith("F ch02-beta: it holds") for p in V.validate(book, home=""))


def test_an_orphaned_notebook_and_a_broken_one_are_named(book):
    both(book)
    shutil.copy(CH.notebook(book, "ch02-beta"), book / "notebooks" / "ch03-gone.ipynb")
    CH.notebook(book, "ch01-alpha").write_text("{not json")
    problems = V.validate(book, home="")
    assert any(p.startswith("A ch01-alpha: not a valid notebook") for p in problems)
    assert any(p.startswith("E notebooks/ch03-gone.ipynb") for p in problems)


def test_validate_exits_1_and_lists_every_failure(book):
    r = subprocess.run([sys.executable, str(VALIDATE), "--root", str(book)], capture_output=True, text=True)
    assert r.returncode == 1 and r.stdout.count("FAIL A") == 2


# -------------------------------------- reusing outputs, without a kernel ---
def stage(name, number):
    spec = importlib.util.spec_from_file_location(f"stage{number}_under_test", REPO / "code" / name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


S02 = stage("02_notebooks.py", "02")
S03 = stage("03_execute.py", "03")
NO_KERNEL = ["the test says so"]


def outputs(path):
    nb = nbformat.read(path, as_version=4)
    return [(c.id, c.outputs, c.execution_count) for c in nb.cells if c.cell_type == "code"], nb


def edit_and_rerun(book, text, fresh=False, slug="ch01-alpha", capsys=None):
    """Append `text` to the source, rebuild it (stage 02), and run stage 03 with no kernel."""
    with open(CH.source(book, slug), "a") as fh:
        fh.write(text)
    S02.build_one(book, CH.load(book), slug)
    return S03.execute_one(book, CH.load(book), slug, fresh, NO_KERNEL)


def test_a_prose_edit_keeps_the_outputs_without_a_kernel(book):
    both(book)
    before, old = outputs(CH.notebook(book, "ch01-alpha"))
    assert edit_and_rerun(book, "\nA new sentence. It is prose. It runs nothing.\n")
    after, nb = outputs(CH.notebook(book, "ch01-alpha"))
    assert after == before
    assert nb.metadata["book"]["executed_from"] == old.metadata["book"]["freshness"]["source"]
    assert nb.metadata["book"]["freshness"]["source"] != old.metadata["book"]["freshness"]["source"]
    assert "A new sentence." in nb.cells[-1].source
    assert V.validate(book, home="") == []


def test_reused_outputs_are_reused_again_unchanged(book):
    both(book)
    edit_and_rerun(book, "\nA first edit. It is prose. It runs nothing.\n")
    first = nbformat.read(CH.notebook(book, "ch01-alpha"), as_version=4).metadata["book"]["executed_from"]
    edit_and_rerun(book, "\nA second edit. It is prose. It runs nothing.\n")
    assert nbformat.read(CH.notebook(book, "ch01-alpha"), as_version=4).metadata["book"]["executed_from"] == first


@pytest.mark.parametrize("change", ["code", "data", "fresh", "error"])
def test_outputs_are_not_reused_when_they_could_differ(book, capsys, change):
    both(book)
    if change == "error":
        executed(book, "ch01-alpha", outputs=[
            nbformat.v4.new_output("error", ename="KeyError", evalue="x", traceback=[])])
    if change == "data":
        with open(book / "data" / "ch01" / "values.csv", "a") as fh:
            fh.write("2023,9\n")
    text = "\n```{python}\nprint(2)\n```\n" if change == "code" else "\nProse only. It runs nothing. Still.\n"
    before = CH.notebook(book, "ch01-alpha").read_bytes()
    assert not edit_and_rerun(book, text, fresh=change == "fresh")
    assert "cannot execute, the notebook environment is not ready" in capsys.readouterr().err
    assert CH.notebook(book, "ch01-alpha").read_bytes() == before


# ------------------------------------------------- execution, with a kernel ---
def run(stage, root, *args):
    return subprocess.run([sys.executable, str(REPO / "code" / stage), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=600)


@needs_kernel
def test_the_fixture_book_executes_and_validates(book):
    assert run("02_notebooks.py", book).returncode == 0
    r = run("03_execute.py", book)
    assert r.returncode == 0, r.stderr
    alpha = nbformat.read(CH.notebook(book, "ch01-alpha"), as_version=4)
    beta = nbformat.read(CH.notebook(book, "ch02-beta"), as_version=4)
    sentence = alpha.cells[5].outputs[0]["data"]["text/markdown"]
    assert sentence == "The value grew by 50% from 2020 to 2022."
    widget, website = beta.cells[3], beta.cells[4]
    assert widget.metadata["tags"] == ["widget"] and widget.outputs == []
    assert "text/html" in website.outputs[0]["data"] and "MathJax.js" not in json.dumps(website.outputs)
    assert "widgets" not in beta.metadata and "built_from" not in beta.metadata["book"]
    assert all("execution" not in c.metadata for c in beta.cells)
    r = run("04_validate.py", book)
    assert r.returncode == 0, r.stdout


@needs_kernel
def test_a_failing_cell_leaves_the_committed_notebook_alone(book):
    src = book / "src" / "ch01-alpha.qmd"
    src.write_text(src.read_text().replace('data("values.csv")', 'data("missing.csv")'))
    assert run("02_notebooks.py", book, "ch01-alpha").returncode == 0
    r = run("03_execute.py", book, "ch01-alpha")
    assert r.returncode == 1 and "EXECUTION FAILED" in r.stderr
    assert (book / "data/derived/notebooks/ch01-alpha.failed.ipynb").exists()
    assert not CH.notebook(book, "ch01-alpha").exists()


@needs_kernel
def test_a_built_notebook_older_than_its_source_is_refused(book):
    assert run("02_notebooks.py", book, "ch01-alpha").returncode == 0
    src = book / "src" / "ch01-alpha.qmd"
    src.write_text(src.read_text() + "\nOne more line.\n")
    r = run("03_execute.py", book, "ch01-alpha")
    assert r.returncode == 1 and "older than its source" in r.stderr
