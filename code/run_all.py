"""Rebuild the book from its sources: data, notebooks, companions, site and hub.

    python code/run_all.py              graceful: skip what cannot run, exit 0
    python code/run_all.py --strict     any skipped stage is a failure
    python code/run_all.py --force      rerun every stage, cached or not
    python code/run_all.py --fresh      --force, and execute every notebook again even
                                        where stage 03 could keep its saved outputs

A STAGE WHOSE INPUTS HAVE NOT CHANGED IS NOT RERUN. Each stage that stages() declares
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

THE STAGES COME FROM book.yml. For every chapter of its table of contents:

    02_notebooks.py <slug>   src/<slug>.qmd -> data/derived/notebooks/<slug>.ipynb
    03_execute.py <slug>     -> notebooks/<slug>.ipynb, executed, with a freshness record

and once for the book, 04_validate.py, the hard gates on every notebook, then
05_companions.py, which builds the quiz pages, renders the lecture decks and
the app pages, and builds the other companions into build/companions/, then 06_assemble.py,
which writes the public site, with those companions, into build/site/ and the
hub, with its AI layer, into build/hub/. Each chapter is its own stage, so
editing one chapter rebuilds and re-executes that chapter only, and when only
its prose changed, stage 03 keeps the saved outputs instead of executing it
(issue #13). Before a notebook is executed, the Colab-pinned environment is
built if it is missing or stale (code/tools/nbenv.py build). An empty table of
contents declares stages 05 and 06 alone, because the pages of the site stand
without a chapter.

`--root DIR` runs the pipeline on another book folder, with its own cache; the
tests use it on the fixture book.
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
import chapters as CH  # noqa: E402
from book import BookError  # noqa: E402
from cache import Cache, Stage  # noqa: E402

LOCK = ROOT / "requirements-notebook.txt"
NBENV = HERE / "tools" / "nbenv.py"


def manifest(root: pathlib.Path) -> pathlib.Path:
    return root / "data" / "derived" / "_cache" / "manifest.json"


def stages(root: pathlib.Path = ROOT, fresh: bool = False) -> list[Stage]:
    """What each stage reads and writes. The code a stage imports from code/
    and the environment are added by cache.py, so only data and sources
    belong here."""
    slugs = CH.load(root).slugs()
    extra = () if root == ROOT else ("--root", str(root))
    build = [Stage(HERE / "02_notebooks.py", args=(*extra, slug),
                   inputs=(CH.source(root, slug), root / "book.yml"),
                   outputs=(CH.built(root, slug),))
             for slug in slugs]
    execute = [Stage(HERE / "03_execute.py", args=(*extra, *(("--fresh",) if fresh else ()), slug),
                     inputs=(CH.built(root, slug), LOCK)
                     + ((CH.data_dir(root, slug),) if CH.data_dir(root, slug).is_dir() else ()),
                     outputs=(CH.notebook(root, slug),))
               for slug in slugs]
    validate = [Stage(HERE / "04_validate.py", args=extra,
                      inputs=(root / "notebooks", root / "src", root / "book.yml", LOCK))]
    # The companions (code/05_companions.py) are built from their sources in companions/, declared
    # when they exist, and from the engines in code/assets/, which no stage imports. A deck and an
    # app page also read the saved charts of their notebook: notebooks/ is declared whenever there
    # is a deck or an app configuration and a chapter, because stage 03 writes it before this stage
    # runs. An app page carries the format and the includes of the site skeleton, declared with it.
    banks = root / "companions" / "quizzes" / "banks"
    decks, mindmaps = root / "companions" / "slides", root / "companions" / "mindmaps"
    app_configs = root / "companions" / "apps"
    site = root / "site" if (root / "site").is_dir() else ROOT / "site"
    companions = [Stage(HERE / "05_companions.py", args=extra,
                        inputs=tuple(p for p in (root / "book.yml", root / "src", banks, decks, mindmaps,
                                                 app_configs) if p.exists())
                        + ((root / "notebooks",) if slugs and (decks.is_dir() or app_configs.is_dir()) else ())
                        + ((site,) if app_configs.is_dir() else ())
                        + (HERE / "assets",),
                        outputs=(root / "build" / "companions",))]
    # The site and the hub are assembled even for a book with no chapter yet: their pages stand alone.
    # Sources are declared when they exist; notebooks/ whenever there is a chapter, because
    # stage 03 writes it before this stage runs (filtered here, a first run would key without it).
    hub = root / "hub" if (root / "hub").is_dir() else ROOT / "hub"
    sources = [root / "book.yml", root / "src", site, hub, root / "LICENSE"] + [CH.data_dir(root, s) for s in slugs]
    # build/companions is declared always: stage 05 writes it, even empty, before this stage runs.
    assemble = [Stage(HERE / "06_assemble.py", args=extra,
                      inputs=tuple(p for p in sources if p.exists()) + ((root / "notebooks",) if slugs else ())
                      + (root / "build" / "companions",),
                      outputs=(root / "build" / "site", root / "build" / "hub"))]
    return (build + execute + validate if slugs else []) + companions + assemble


def banner(lines: list[str]) -> None:
    width = max(len(x) for x in lines) + 2
    print("+" + "-" * width + "+")
    for line in lines:
        print("| " + line.ljust(width - 1) + "|")
    print("+" + "-" * width + "+")


def run_stage(stage: Stage, env: dict) -> None:
    print(f"=== running {stage.name} ===", flush=True)
    result = subprocess.run([sys.executable, str(stage.script.resolve()), *stage.args],
                            env=env, cwd=str(ROOT))
    if result.returncode != 0:
        raise SystemExit(
            f"{stage.name} exited {result.returncode}. "
            "Nothing after it ran, so the committed outputs are still "
            "consistent with the last successful run.")


def run_cached(stages: list[Stage], env: dict, cache: Cache, force: bool,
               run=None) -> int:
    """Run each stage unless it is up to date; return how many ran."""
    run = run or (lambda stage: run_stage(stage, env))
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


def kernel_ready(env: dict) -> str | None:
    """Build the notebook environment if needed; the reason it cannot be, or None."""
    result = subprocess.run([sys.executable, str(NBENV), "build"], env=env, cwd=str(ROOT))
    if result.returncode != 0:
        return "code/tools/nbenv.py build failed (is uv installed?)"
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--strict", action="store_true",
                    help="treat a skipped stage as a failure (CI mode)")
    ap.add_argument("--force", action="store_true",
                    help="rerun every stage even when its inputs are unchanged")
    ap.add_argument("--fresh", action="store_true",
                    help="--force, and execute every notebook even when only its prose changed")
    ap.add_argument("--root", type=pathlib.Path, default=ROOT,
                    help="the book folder (default: this repository)")
    args = ap.parse_args(argv)
    args.force = args.force or args.fresh
    root = args.root.resolve()

    try:
        declared = stages(root, args.fresh)
    except BookError as exc:
        print(exc, file=sys.stderr)
        return 1
    env = dict(os.environ)
    cache = Cache(root, manifest(root))
    cache.use_environment(env)
    pending = [s for s in declared if s.script.name == "03_execute.py"
               and (args.force or not cache.check(s)[0])]
    if pending:
        why = kernel_ready(env)
        if why:
            banner([f"Skipped: executing {len(pending)} notebook(s) and everything after it.",
                    f"Reason: {why}.",
                    "Every committed notebook is untouched."])
            if args.strict:
                return 1
            declared = [s for s in declared if s.script.name == "02_notebooks.py"]
    ran = run_cached(declared, env, cache, args.force)
    print(f"=== done: {ran} stage(s) ran, {len(declared) - ran} up to date ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
