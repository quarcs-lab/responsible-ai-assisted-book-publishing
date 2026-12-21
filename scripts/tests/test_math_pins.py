"""run_all.py pins the numerical libraries so every x86-64 runner computes alike (#11).

Two GitHub runners with different CPUs wrote `data/clean/panel.parquet` with six
values one unit apart in the last place. These tests hold the pins to what they
must be, and check that the installed NumPy honours them.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("run_all_pins", REPO / "code" / "run_all.py")
RA = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RA)


def test_x86_pins_openblas_and_switches_off_every_avx512_target():
    pins = RA.math_pins("x86_64", ["X86_V3", "X86_V4", "AVX512_ICL"])
    assert pins == {"OPENBLAS_CORETYPE": "Haswell", "OPENBLAS_NUM_THREADS": "1",
                    "NPY_DISABLE_CPU_FEATURES": "X86_V4 AVX512_ICL"}


def test_older_numpy_feature_names_are_covered():
    pins = RA.math_pins("AMD64", ["AVX2", "AVX512F", "AVX512_SKX", "FMA3"])
    assert pins["NPY_DISABLE_CPU_FEATURES"] == "AVX512F AVX512_SKX"


def test_a_build_without_avx512_targets_still_pins_openblas():
    assert RA.math_pins("x86_64", ["X86_V3"]) == {"OPENBLAS_CORETYPE": "Haswell",
                                                  "OPENBLAS_NUM_THREADS": "1"}


def test_nothing_is_pinned_off_x86():
    assert RA.math_pins("arm64", ["ASIMDHP", "SVE"]) == {}


def test_the_installed_numpy_honours_the_pins():
    pins = RA.math_pins("x86_64", RA.numpy_dispatch())
    if "NPY_DISABLE_CPU_FEATURES" not in pins:
        return                      # this NumPy build has no AVX-512 target to switch off
    probe = ("from numpy._core import _multiarray_umath as m; "
             "import sys; names = sys.argv[1].split(); "
             "print(all(m.__cpu_features__[n] is False for n in names))")
    out = subprocess.run([sys.executable, "-c", probe, pins["NPY_DISABLE_CPU_FEATURES"]],
                         env={**os.environ, **pins}, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "True", out.stderr
