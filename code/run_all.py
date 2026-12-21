"""Reproduce every table and figure in the paper from the raw data.

    python code/run_all.py              graceful: skip what cannot run, exit 0
    python code/run_all.py --strict     any skipped stage is a failure
    python code/run_all.py --force      rerun every stage, cached or not
    python code/run_all.py --fixtures   the whole pipeline on synthetic data

A STAGE WHOSE INPUTS HAVE NOT CHANGED IS NOT RERUN. Each stage in STAGES below
declares the data it reads and the files it writes, and `code/cache.py` keys it
by the hash of those inputs, its code and the environment (issue #12). A stage
is "up to date" only when that key matches its last successful run and its
outputs are still exactly what it wrote. `--force` ignores the cache, and CI's
`reproduce` job always uses it. Fixture mode never uses the cache.

THREE MODES, AND WHY THERE ARE THREE.

Graceful is for a person who has just cloned the repository and may not have
the raw file yet. It reports what is missing and what that blocks, and it
promises in writing that the committed outputs were left alone. A pipeline that
crashes with a traceback teaches nothing about what to do next.

Strict is for continuous integration, where a skipped stage is exactly the
failure you want to hear about. Without it, a machine with no data would report
a green build for a pipeline that ran nothing.

Fixtures runs every stage end to end on a synthetic Penn World Table with
defects planted on purpose, writing only under `data/derived/_fixture_run/`.
That is what makes the pipeline testable without a two-minute wait and without
any risk to the committed `tables/` and `figures/`.

STAGES RUN AS SUBPROCESSES, NOT AS IMPORTS. `code/config.py` reads the fixture
switch from the environment once, at import, so fixture mode has to reach a
fresh interpreter. Running stages in this process would bind the real config
first and then quietly write synthetic results into the committed outputs.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import platform
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import config as C          # noqa: E402
from cache import Cache, Stage  # noqa: E402

# What each stage reads and writes. The code a stage imports from code/ and the
# environment are added by cache.py, so only data belongs here. A test checks
# that every path a stage builds from config is declared, and that every
# committed output is written by exactly one stage.
STAGES = [
    Stage(HERE / "01_build.py",
          inputs=(C.RAW_PWT,),
          outputs=(C.DERIVED / C.PANEL, C.DERIVED / C.BUILD_STATS,
                   C.TABLES / "tab0_attrition.tex")),
    Stage(HERE / "02_validate.py",
          inputs=(C.RAW_PWT, C.DERIVED / C.PANEL, C.DERIVED / C.BUILD_STATS),
          outputs=(C.DERIVED / C.VALIDATION_REPORT,)),
    Stage(HERE / "03_analyze.py",
          inputs=(C.DERIVED / C.PANEL,),
          outputs=tuple(C.TABLES / name for name in (
              "tab1_descriptives.tex", "tab2_levels.tex", "tab3_convergence.tex",
              "taba1_augmented.tex", "taba2_expenditure.tex", "tabb1_countries.tex",
              "tabc1_clustering.tex", C.ESTIMATES_TEX))
          + (C.DERIVED / C.FITS, C.DERIVED / C.FIG_ANNOTATIONS)),
    Stage(HERE / "04_figures.py",
          inputs=(C.DERIVED / C.FIG_ANNOTATIONS,),
          outputs=(C.FIGURES / "fig1_main.pdf", C.FIGURES / "fig2_coefficients.pdf",
                   C.FIGURES / "fig3_dispersion.pdf")),
    Stage(HERE / "05_export_clean.py",
          inputs=(C.DERIVED / C.PANEL, C.DERIVED / C.FITS, C.DERIVED / C.BUILD_STATS,
                  C.CLEAN / "README.md"),
          outputs=tuple(C.CLEAN / name for name in (
              "panel.parquet", "panel.csv", "country_columns.csv", "estimates.csv"))),
]
REAL_STAGES = [s.name for s in STAGES]
FIXTURE_STAGES = ["../scripts/tests/fixtures/make_fixtures.py"] + REAL_STAGES
MANIFEST = C.DERIVED / "_cache" / "manifest.json"


def math_pins(machine: str, dispatch: list[str]) -> dict[str, str]:
    """Environment that makes the numerical libraries take one path on any x86 CPU.

    GitHub's Linux runners are not all the same machine. NumPy picks its float
    routines by CPU at import (on an AVX-512 chip, a vectorised `log` that can
    differ in the last bit), and OpenBLAS picks its kernels and thread count by
    CPU. Two runners therefore wrote `data/clean/panel.parquet` with six values
    one unit apart in the last place (issue #11, D-0025). Switching off NumPy's
    AVX-512 targets and fixing OpenBLAS to its AVX2 ("Haswell") kernels on one
    thread gives every x86-64 machine with AVX2 the same arithmetic.

    The price is speed in heavy linear algebra, which a project may buy back by
    raising OPENBLAS_NUM_THREADS, at the cost of the byte check on its outputs.
    A Mac links NumPy to Apple's Accelerate and its own `log`, so its last bits
    differ anyway; it is checked with a tolerance (compare_outputs.py). On a
    machine that is not x86-64 there is nothing to pin.
    """
    if machine.lower() not in ("x86_64", "amd64"):
        return {}
    pins = {"OPENBLAS_CORETYPE": "Haswell", "OPENBLAS_NUM_THREADS": "1"}
    avx512 = [f for f in dispatch if f.startswith(("X86_V4", "AVX512"))]
    if avx512:
        pins["NPY_DISABLE_CPU_FEATURES"] = " ".join(avx512)
    return pins


def numpy_dispatch() -> list[str]:
    try:
        from numpy._core import _multiarray_umath as m
        return list(m.__cpu_dispatch__)
    except (ImportError, AttributeError):
        return []


def banner(lines: list[str]) -> None:
    width = max(len(x) for x in lines) + 2
    print("+" + "-" * width + "+")
    for line in lines:
        print("| " + line.ljust(width - 1) + "|")
    print("+" + "-" * width + "+")


def run_stage(stage: str, env: dict) -> None:
    path = (HERE / stage).resolve()
    print(f"=== running {pathlib.Path(stage).name} ===", flush=True)
    result = subprocess.run([sys.executable, str(path)], env=env, cwd=str(HERE.parent))
    if result.returncode != 0:
        raise SystemExit(
            f"{pathlib.Path(stage).name} exited {result.returncode}. "
            "Nothing after it ran, so the committed outputs are still "
            "consistent with the last successful run.")


def run_cached(stages: list[Stage], env: dict, cache: Cache, force: bool,
               run=None) -> int:
    """Run each stage unless it is up to date; return how many ran."""
    run = run or (lambda stage: run_stage(stage.name, env))
    cache.use_environment(env)   # the math pins are part of every key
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
    ap.add_argument("--fixtures", action="store_true",
                    help="run the whole pipeline on synthetic test data")
    args = ap.parse_args()

    env = dict(os.environ)
    pins = math_pins(platform.machine(), numpy_dispatch())
    env.update(pins)
    if pins:
        print("=== math pinned for byte-stable output: "
              + ", ".join(f"{k}={v}" for k, v in sorted(pins.items())) + " ===")
    if args.fixtures:
        env["PWT_FIXTURES"] = "1"
        print("=== fixture mode: writing only under "
              "data/derived/_fixture_run/ ===")
        for stage in FIXTURE_STAGES:
            run_stage(stage, env)
        print("=== done: the pipeline ran end to end on synthetic data ===")
        return

    env.pop("PWT_FIXTURES", None)
    status = C.data_status()
    skipped: list[str] = []

    if not status["raw_pwt"]:
        banner([
            f"{C.RAW_PWT.relative_to(C.ROOT)} is not on disk.",
            "Ran: nothing.  Blocked: stages 01 to 05.",
            "Committed tables/ and figures/ are untouched.",
            "See data/raw/README.md for how to restore it.",
        ])
        skipped = list(REAL_STAGES)
    else:
        print(f"=== input: {C.RAW_PWT.name} ({status['raw_pwt_mb']} MB) ===")
        ran = run_cached(STAGES, env, Cache(C.ROOT, MANIFEST), args.force)
        fresh = len(STAGES) - ran
        print(f"=== done: {ran} stage(s) ran, {fresh} up to date; "
              "tables/ and figures/ follow from data/raw/ ===")

    if skipped and args.strict:
        raise SystemExit(
            f"--strict: {len(skipped)} stage(s) were skipped: "
            f"{', '.join(skipped)}")


if __name__ == "__main__":
    main()
