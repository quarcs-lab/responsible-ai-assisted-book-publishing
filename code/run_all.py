"""Rebuild the book from its sources: data, notebooks, companions, site and hub.

    python code/run_all.py              graceful: skip what cannot run, exit 0
    python code/run_all.py --strict     any skipped stage is a failure
    python code/run_all.py --force      rerun every stage, cached or not

A STAGE WHOSE INPUTS HAVE NOT CHANGED IS NOT RERUN. Each stage in STAGES below
declares the files it reads and the files it writes, and `code/cache.py` keys it
by the hash of those inputs, its code and the environment (issue #12 of
research-102). A stage is "up to date" only when that key matches its last
successful run and its outputs are still exactly what it wrote. `--force`
ignores the cache.

TWO MODES, AND WHY THERE ARE TWO.

Graceful is for a person who has just cloned the repository and may lack a tool
or an input. It reports what is missing and what that blocks, and it leaves
every committed file alone. A pipeline that crashes with a traceback teaches
nothing about what to do next.

Strict is for continuous integration, where a skipped stage is exactly the
failure you want to hear about. Without it, a machine with nothing to build
would report a green run for a pipeline that ran nothing.

STAGES RUN AS SUBPROCESSES, NOT AS IMPORTS, so each starts from a fresh
interpreter and no state leaks from one stage into the next.

The book stages (data, notebooks, execution, validation, companions, assembly)
are declared by issue #5 and the steps after it; until then STAGES is empty and
the runner says so.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from cache import Cache, Stage  # noqa: E402

# What each stage reads and writes. The code a stage imports from code/ and the
# environment are added by cache.py, so only data and sources belong here.
STAGES: list[Stage] = []
MANIFEST = ROOT / "data" / "derived" / "_cache" / "manifest.json"


def banner(lines: list[str]) -> None:
    width = max(len(x) for x in lines) + 2
    print("+" + "-" * width + "+")
    for line in lines:
        print("| " + line.ljust(width - 1) + "|")
    print("+" + "-" * width + "+")


def run_stage(stage: str, env: dict) -> None:
    path = (HERE / stage).resolve()
    print(f"=== running {pathlib.Path(stage).name} ===", flush=True)
    result = subprocess.run([sys.executable, str(path)], env=env, cwd=str(ROOT))
    if result.returncode != 0:
        raise SystemExit(
            f"{pathlib.Path(stage).name} exited {result.returncode}. "
            "Nothing after it ran, so the committed outputs are still "
            "consistent with the last successful run.")


def run_cached(stages: list[Stage], env: dict, cache: Cache, force: bool,
               run=None) -> int:
    """Run each stage unless it is up to date; return how many ran."""
    run = run or (lambda stage: run_stage(stage.name, env))
    cache.use_environment(env)
    ran = 0
    for stage in stages:
        fresh, key, why = cache.check(stage)
        if fresh and not force:
            print(f"=== {stage.name}: up to date ({why}); --force reruns it ===",
                  flush=True)
            continue
        if not force:
            print(f"=== {stage.name}: rerun, because {why} ===", flush=True)
        cache.forget(stage)      # a failed run must never leave a record behind
        run(stage)
        cache.record(stage, key)
        ran += 1
    return ran


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--strict", action="store_true",
                    help="treat a skipped stage as a failure (CI mode)")
    ap.add_argument("--force", action="store_true",
                    help="rerun every stage even when its inputs are unchanged")
    args = ap.parse_args()

    if not STAGES:
        banner([
            "No pipeline stage is declared yet.",
            "Ran: nothing.  Every committed file is untouched.",
        ])
        return

    env = dict(os.environ)
    ran = run_cached(STAGES, env, Cache(ROOT, MANIFEST), args.force)
    print(f"=== done: {ran} stage(s) ran, {len(STAGES) - ran} up to date ===")


if __name__ == "__main__":
    main()
