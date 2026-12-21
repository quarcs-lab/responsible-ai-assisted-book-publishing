"""The data-notes gate: every chapter data folder has a README that names each of its files (issue #19)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GATE = REPO / "scripts" / "checks" / "data_notes.py"


def run(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GATE), "--root", str(root)], capture_output=True, text=True)


def folder(root: Path, name: str, files: dict[str, str]) -> Path:
    d = root / "data" / name
    for rel, text in files.items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(text)
    return d


def test_a_book_without_chapter_data_skips(tmp_path):
    (tmp_path / "data" / "derived").mkdir(parents=True)          # not a chapter folder
    r = run(tmp_path)
    assert r.returncode == 0 and r.stdout.startswith("SKIP")


def test_named_files_pass(tmp_path):
    folder(tmp_path, "ch01", {"README.md": "- `values.csv`: the values.\n- See raw/prices.csv for prices.\n",
                              "values.csv": "a\n", "raw/prices.csv": "b\n", ".DS_Store": ""})
    folder(tmp_path, "appA", {"README.md": "[the file](table.csv) and then notes.csv.\n", "table.csv": "c\n",
                              "notes.csv": "d\n"})
    r = run(tmp_path)
    assert r.returncode == 0 and "2 folder(s), 0 problem(s)" in r.stdout, r.stdout


def test_a_folder_without_notes_fails(tmp_path):
    folder(tmp_path, "ch05", {"values.csv": "a\n"})
    r = run(tmp_path)
    assert r.returncode == 1 and "data/ch05: D1" in r.stdout


@pytest.mark.parametrize("notes", [
    "Nothing named here.\n",
    "- `values.csv.bak` is another file.\n",     # a longer name is not the file
    "- `old-values.csv`\n",
    "- `raw/values.csv`\n",                      # the same name in another folder
])
def test_a_file_the_notes_do_not_name_fails(tmp_path, notes):
    folder(tmp_path, "ch01", {"README.md": notes, "values.csv": "a\n"})
    r = run(tmp_path)
    assert r.returncode == 1 and "D2 values.csv is not named" in r.stdout, r.stdout


def test_the_data_of_this_book_is_documented():
    r = run(REPO)
    assert r.returncode == 0, r.stdout
