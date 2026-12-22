"""The pipeline as code/run_all.py declares it from book.yml (issue #9).

The declarations are tested everywhere. The full run on a copy of the fixture
book needs the Colab-pinned kernel and skips where .venv-nb/ is not built.
"""
from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "scripts" / "tests" / "fixtures" / "book"
RUN_ALL = REPO / "code" / "run_all.py"
spec = importlib.util.spec_from_file_location("run_all_for_pipeline", RUN_ALL)
RA = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = RA
spec.loader.exec_module(RA)

HAS_KERNEL = (REPO / ".venv-nb" / "bin" / "python").exists()


@pytest.fixture
def book(tmp_path):
    root = tmp_path / "book"
    shutil.copytree(FIXTURE, root)
    return root


def test_each_chapter_gets_a_build_and_an_execute_stage_then_validation_and_assembly(book):
    declared = RA.stages(book)
    names = [s.name.replace(f"--root {book} ", "") for s in declared]
    assert names == ["02_notebooks.py ch01-alpha", "02_notebooks.py ch02-beta",
                     "03_execute.py ch01-alpha", "03_execute.py ch02-beta", "04_validate.py --root " + str(book),
                     "05_companions.py --root " + str(book), "06_assemble.py --root " + str(book)]
    alpha, beta = declared[2], declared[3]
    assert book / "data" / "ch01" in alpha.inputs and RA.LOCK in alpha.inputs
    assert not any("data/ch02" in str(p) for p in beta.inputs)   # no data folder, no input
    assert alpha.outputs == (book / "notebooks" / "ch01-alpha.ipynb",)
    companions, assemble = declared[5], declared[6]
    assert companions.outputs == (book / "build" / "companions",)
    assert RA.HERE / "assets" in companions.inputs                # the quiz engine, which no stage imports
    assert book / "build" / "companions" in assemble.inputs       # stage 06 copies what stage 05 built


def test_the_banks_are_an_input_of_stage_05_only_when_the_book_has_them(book):
    banks = book / "companions" / "quizzes" / "banks"
    assert banks not in RA.stages(book)[5].inputs
    banks.mkdir(parents=True)
    assert banks in RA.stages(book)[5].inputs


def test_a_deck_makes_its_sources_and_the_notebooks_inputs_of_stage_05(book):
    decks, mindmaps = book / "companions" / "slides", book / "companions" / "mindmaps"
    assert not {decks, mindmaps, book / "notebooks"} & set(RA.stages(book)[5].inputs)
    decks.mkdir(parents=True)
    mindmaps.mkdir(parents=True)
    assert {decks, mindmaps, book / "notebooks"} <= set(RA.stages(book)[5].inputs)


def test_fresh_asks_only_the_execute_stages_to_execute_anew(book):
    declared = RA.stages(book, fresh=True)
    assert [("--fresh" in s.args) for s in declared] == [False, False, True, True, False, False, False]


def test_the_real_book_runs_without_a_root_argument():
    assert all("--root" not in s.args for s in RA.stages(REPO))


def run_all(root, *args):
    return subprocess.run([sys.executable, str(RUN_ALL), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=900)


def test_an_empty_table_of_contents_builds_the_companions_and_assembles_the_site_and_the_hub_alone(book):
    (book / "book.yml").write_text((book / "book.yml").read_text().replace(
        "      chapters: [ch01-alpha, ch02-beta]\n", "      chapters: []\n"))
    r = run_all(book)
    assert r.returncode == 0 and "2 stage(s) ran, 0 up to date" in r.stdout, r.stdout + r.stderr
    assert (book / "build" / "companions").is_dir() and not any((book / "build" / "companions").iterdir())
    assert (book / "build" / "site" / "index.qmd").is_file()
    assert (book / "build" / "hub" / "llms.txt").is_file() and (book / "build" / "hub" / "for-ai.qmd").is_file()
    assert not (book / "build" / "site" / "notebooks").exists()


def test_a_broken_book_yml_stops_the_run(book):
    (book / "book.yml").write_text((book / "book.yml").read_text().replace("year: 2026", "year: soon"))
    r = run_all(book)
    assert r.returncode == 1 and "book.year" in r.stderr


@pytest.mark.skipif(not HAS_KERNEL, reason=".venv-nb/ is not built here (CI never builds it)")
def test_a_second_run_does_nothing_and_an_edit_reruns_its_chapter_only(book):
    first = run_all(book)
    assert first.returncode == 0, first.stdout + first.stderr
    assert "7 stage(s) ran, 0 up to date" in first.stdout
    second = run_all(book)
    assert "0 stage(s) ran, 7 up to date" in second.stdout
    with (book / "src" / "ch02-beta.qmd").open("a") as fh:
        fh.write("\nOne more sentence.\n")
    third = run_all(book)
    assert "5 stage(s) ran, 2 up to date" in third.stdout       # 05 reads the chapter titles in src/
    assert (book / "build" / "site" / "notebooks" / "ch02-beta.ipynb").read_bytes() == \
        (book / "notebooks" / "ch02-beta.ipynb").read_bytes()
    assert "03_execute.py --root" in third.stdout and "ch01-alpha: up to date" in third.stdout


def test_an_app_configuration_makes_its_sources_the_notebooks_and_the_site_inputs_of_stage_05(book):
    configs = book / "companions" / "apps"
    site = RA.ROOT / "site"                     # the fixture has none: the template's skeleton
    assert not {configs, book / "notebooks", site} & set(RA.stages(book)[5].inputs)
    configs.mkdir(parents=True)
    assert {configs, book / "notebooks", site} <= set(RA.stages(book)[5].inputs)
