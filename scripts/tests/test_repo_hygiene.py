"""The repository hygiene rules (issue #5), tested on synthetic file lists.

The check is a pure function of (path, size, mode, is_new) records, so each rule
is tested without a git repository: a file over the limit, a key file, a
nested repository, and raw data added with and without the deliberate switch.
"""
from __future__ import annotations

import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("repo_hygiene", ROOT / "scripts/checks/repo_hygiene.py")
H = importlib.util.module_from_spec(spec)
spec.loader.exec_module(H)

MB = 1024 * 1024


def run(entries, staged=True, allow_raw=False, submodules=frozenset()):
    return H.check(entries, staged=staged, allow_raw=allow_raw, submodules=set(submodules))


def test_clean_files_pass():
    assert run([("code/01_build.py", 9_000, "100644", True),
                ("docs/guide/README.md", 4_000, "100644", True)]) == []


def test_file_over_50_mb_is_refused():
    out = run([("data/clean/big.parquet", 60 * MB, "100644", True)])
    assert len(out) == 1 and "50 MB" in out[0]


def test_file_at_the_limit_passes():
    assert run([("data/clean/ok.parquet", 50 * MB, "100644", True)]) == []


def test_secret_names_are_refused():
    for path in [".env", "config/.env.local", "keys/server.pem", "id_ed25519",
                 "deploy.key", "gee/service-account-1234.json", "credentials.json"]:
        assert run([(path, 100, "100644", True)]), path


def test_secret_templates_are_allowed():
    assert run([(".env.example", 100, "100644", True)]) == []


def test_undeclared_nested_repository_is_refused():
    out = run([("data/raw/dose", 0, "160000", True)])
    assert len(out) == 1 and "embedded repository" in out[0]


def test_declared_submodule_passes():
    assert run([("vendor/lib", 0, "160000", True)], submodules={"vendor/lib"}) == []


def test_new_raw_data_needs_the_switch():
    entry = [("data/raw/new_input.csv", 1_000, "100644", True)]
    assert run(entry) and "ALLOW_RAW_DATA" in run(entry)[0]
    assert run(entry, allow_raw=True) == []


def test_raw_readme_and_changed_raw_files_pass():
    assert run([("data/raw/README.md", 1_000, "100644", True)]) == []
    assert run([("data/raw/pwt110.dta", 3_700_000, "100644", False)]) == []


def test_full_scan_ignores_the_raw_rule():
    # In CI every committed file is checked; raw data already in HEAD is fine.
    assert run([("data/raw/new_input.csv", 1_000, "100644", False)], staged=False) == []


def test_head_of_this_repository_is_clean():
    import os
    import subprocess
    cwd = os.getcwd()
    try:
        os.chdir(ROOT)
        entries = list(H.head_entries())
    finally:
        os.chdir(cwd)
    assert entries, "git ls-tree returned nothing"
    assert H.check(entries, staged=False, allow_raw=False, submodules=set()) == []
    assert subprocess.run(["git", "--version"], capture_output=True).returncode == 0


def test_staged_rename_to_a_secret_name_is_seen(tmp_path, monkeypatch):
    """A tracked file renamed to `.env` must reach the rules as a new file."""
    import subprocess

    def g(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    g("init", "-q")
    g("config", "user.email", "t@example.invalid")
    g("config", "user.name", "test")
    (tmp_path / "notes.txt").write_text("API_KEY=placeholder\n")
    g("add", "notes.txt")
    g("commit", "-q", "-m", "init")
    g("mv", "notes.txt", ".env")
    monkeypatch.chdir(tmp_path)
    entries = list(H.staged_entries())
    assert (".env", len("API_KEY=placeholder\n"), "100644", True) in entries
    assert H.check(entries, staged=True, allow_raw=False, submodules=set())
