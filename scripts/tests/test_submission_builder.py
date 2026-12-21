"""The submission builder ships the code the replication runner uses, and nothing else.

`scripts/submission/build_submission.py` copies a list of modules from `code/`
into `submission/replication/code/`, and `scripts/replication/run_replication.py`
stages a list of modules into its sandbox. The two lists must be the same, or
the package a referee downloads either misses a module the runner imports or
ships one it never reads. The builder therefore reads the runner's list rather
than keeping its own, and this file holds that in place.

The second test is the one that bites in a new project. A project that renames
or removes a module, as every project does when it replaces the worked example,
must update the runner's list, and a stale name there fails here at pytest
rather than at the end of a submission build.
"""
from __future__ import annotations

import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def load(rel: str, name: str):
    """Import a script by path, as the builder imports the runner."""
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_builder_ships_exactly_the_runner_list():
    builder = load("scripts/submission/build_submission.py", "build_submission")
    runner = load("scripts/replication/run_replication.py", "run_replication")
    assert builder.REPLICATION_CODE == list(runner.CODE_FILES)


def test_every_listed_module_exists():
    runner = load("scripts/replication/run_replication.py", "run_replication")
    missing = [name for name in runner.CODE_FILES if not (ROOT / "code" / name).is_file()]
    assert not missing, (
        f"scripts/replication/run_replication.py lists {missing} in CODE_FILES, "
        "but code/ has no such file; update the list when a module is renamed or removed")
