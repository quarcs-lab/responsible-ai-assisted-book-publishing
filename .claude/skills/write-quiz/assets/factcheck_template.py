#!/usr/bin/env python3
"""Fact-check for companions/quizzes/banks/chNN.json: every number and model claim in the bank.

Copy to companions/quizzes/checks/chNN_factcheck.py, set CHAPTER, then fill the blocks:

  0. CHAPTER CONSTANTS  the chapter's own parameter values (its running example, the Key-result
                        examples), each with the Key result or section of src/chNN-*.qmd it comes
                        from. The quiz quotes no real-data numbers, so nothing is downloaded.
  1. FACTS     the model as small functions (the chapter's Key-result equations) and the EXACT values
               every item needs (print a facts sheet). Write the bank only from these printed values,
               rounding from the exact value (never re-round an already rounded number).
  2. CHECKS    one check per number quoted in the bank, in the same rounding the bank uses, including
               every distractor's arithmetic (each distractor value is the result of a NAMED mistake:
               "used s instead of s/(n+d)", "forgot the exponent 3/2", ...).
  3. CLAIMS    one check per qualitative model claim an item relies on (signs of comparative statics,
               orderings, "converges", "grows faster below the steady state"), verified numerically
               (a finite difference, a simulation, sympy) rather than taken from the chapter's prose.

Pitfalls: Python's round() rounds halves to even (round(62.5) == 62), so compare f-strings or exact
values for .5 cases; "x% higher" vs "x percentage points higher"; elasticities are approximations,
so phrase what-if values as "closest to" or "about" and check the exact value is nearest to the key;
a product of rounded shown factors must equal the shown result (or show the factors symbolically).

Run (from the root of the repository):
    .venv/bin/python -I companions/quizzes/checks/chNN_factcheck.py      (exit 1 on any failure)

The merge gate (scripts/checks/quizzes.py) runs it the same way on every pull request, so it may use
the standard library and numpy only: the packages of the tooling environment.
"""

import json
import re
import sys
from pathlib import Path

import numpy as np  # noqa: F401  (most chapters need it)

CHAPTER = "chNN"  # <- set me, e.g. "ch05"
QUIZZES = Path(__file__).resolve().parents[1]

checks: dict[str, bool] = {}


def check(label: str, ok: bool) -> None:
    checks[label] = bool(ok)


def close(a: float, b: float, tol: float = 1e-9) -> bool:
    return abs(a - b) <= tol * max(1.0, abs(b))


# ---------------------------------------------------------------- 0. CHAPTER CONSTANTS
# Each constant names where the chapter gives it, e.g. Islandia's values in
# src/ch05-the-solow-growth-model.qmd (Model in code, the numerical checks): A, s, d = 1.0, 0.4, 0.1.
# The example below is a "Suppose" economy instead:
# A, s, d = 1.0, 0.2, 0.1

# ---------------------------------------------------------------- 1. FACTS
# def k_star(A, s, d, n=0.0):
#     """Steady-state capital per person, k* = (s A / (n + d))^(3/2)   (Key result, equation 3)."""
#     return (s * A / (n + d)) ** 1.5
# ks = k_star(A, s, d)
# ys = A * ks ** (1 / 3)
# print(f"k*={ks:.6f}  y*={ys:.6f}  c*={(1 - s) * ys:.6f}")

# ---------------------------------------------------------------- 2. CHECKS
# check("E04 key: y* = 1.41", f"{ys:.2f}" == "1.41")
# check("E04 distractor B (forgot the exponent: s/d) = 2.00", f"{s * A / d:.2f}" == "2.00")

# ---------------------------------------------------------------- 3. CLAIMS
# h = 1e-6
# check("y* rises with s", k_star(A, s + h, d) > k_star(A, s, d))
# check("elasticity of y* w.r.t. s is 1/2", close(np.log(k_star(A, s * 1.01, d) ** (1/3) / ys) / np.log(1.01), 0.5, 1e-6))

# ---------------------------------------------------------------- report
bank = json.loads((QUIZZES / "banks" / f"{CHAPTER}.json").read_text(encoding="utf-8"))
for label, ok in checks.items():
    print(("OK  " if ok else "FAIL"), label)
nums = set()
for s_ in ("practice", "exam"):
    for item in bank[s_]:
        blob = json.dumps({k: v for k, v in item.items() if k != "id"}, ensure_ascii=False)
        blob = re.sub(r"\\\\[a-zA-Z]+", " ", blob)  # drop KaTeX commands such as \frac, \bar
        nums.update(n.rstrip(".,") for n in re.findall(r"\d[\d,]*\.?\d*", blob))
print("\nNumbers quoted in the bank (each must trace to a check above or be self-evident):")
print(", ".join(sorted(nums, key=lambda x: float(x.replace(",", "") or 0))))
failed = [k for k, ok in checks.items() if not ok]
print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed")
sys.exit(1 if failed or not checks else 0)
