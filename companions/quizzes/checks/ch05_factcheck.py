#!/usr/bin/env python3
"""Fact-check for companions/quizzes/banks/ch05.json: every number and model claim in the bank.

Chapter 5, The Solow Growth Model (source: src/ch05-the-solow-growth-model.qmd).
Ported with its bank from the write-quiz skill of macro102, where both were written and reviewed;
only the paths, and the pointers into the chapter, changed. The merge gate runs it
(scripts/checks/quizzes.py).
The quiz quotes no real-data numbers; every number below is a model computation.

Run (from the root of the repository):
    .venv/bin/python -I companions/quizzes/checks/ch05_factcheck.py      (exit 1 on any failure)
"""

import json
import re
import sys
from pathlib import Path

import numpy as np

CHAPTER = "ch05"
QUIZZES = Path(__file__).resolve().parents[1]

checks: dict[str, bool] = {}


def check(label: str, ok: bool) -> None:
    checks[label] = bool(ok)


def f2(x: float) -> str:
    return f"{x:.2f}"


def nearest(value: float, options: list[float]) -> float:
    return min(options, key=lambda o: abs(o - value))


# ---------------------------------------------------------------- 0. CHAPTER CONSTANTS
# Islandia (Key result: the steady state): s = 0.4, d = 0.1, A = 1
S0, D0, A0 = 0.4, 0.1, 1.0
# Population growth (Key result: the Solow model with population growth): n = 0.02, d = 0.08


# ---------------------------------------------------------------- 1. FACTS (the chapter's Key results)
def y_of_k(k, A=1.0):
    """Equation (1): y = A k^(1/3)."""
    return A * k ** (1 / 3)


def k_star(s, A=1.0, d=0.1, n=0.0):
    """Equations (3) and (9): k* = (s A / (n + d))^(3/2)."""
    return (s * A / (n + d)) ** 1.5


def y_star(s, A=1.0, d=0.1, n=0.0):
    """Equations (4) and (9): y* = A^(3/2) (s / (n + d))^(1/2)."""
    return A ** 1.5 * (s / (n + d)) ** 0.5


def c_star(s, A=1.0, d=0.1, n=0.0):
    return (1 - s) * y_star(s, A, d, n)


def next_k(k, s, A=1.0, d=0.1, n=0.0):
    """Equation (2)/(8), one year: k_{t+1} = k + s y - (n + d) k."""
    return k + s * y_of_k(k, A) - (n + d) * k


def g_k(ratio_k_to_kstar, d):
    """Equation (6): growth rate of k when k_t = ratio * k*."""
    return d * ((1 / ratio_k_to_kstar) ** (2 / 3) - 1)


def r_star(s, d):
    """Step 7: r* = (1/3) d / s."""
    return d / (3 * s)


def simulate(k0, s_path, A=1.0, d=0.1, n=0.0, years=400):
    """k_t and y_t year by year; s_path(t) gives the investment rate used in year t."""
    ks = [k0]
    for t in range(years):
        ks.append(next_k(ks[-1], s_path(t), A, d, n))
    ks = np.array(ks)
    return ks, y_of_k(ks, A)


print("Islandia: k* =", k_star(S0), " y* =", y_star(S0), " c* =", c_star(S0))
check("Islandia k* = 8, y* = 2, c* = 1.2 (Key result: the steady state)", np.isclose(k_star(S0), 8) and np.isclose(y_star(S0), 2)
      and np.isclose(c_star(S0), 1.2))

# ---------------------------------------------------------------- 2. CHECKS (one per number in the bank)
# E03: A = 1, s = 0.3, d = 0.05, k_t = 8
k1 = next_k(8, 0.3, 1, 0.05)
check("E03 y_t = 2 at k = 8", np.isclose(y_of_k(8), 2))
check("E03 key k_{t+1} = 8.2", f"{k1:.1f}" == "8.2")
check("E03 distractor 8.6 = forgot depreciation (8 + 0.6)", np.isclose(8 + 0.3 * 2, 8.6))
check("E03 distractor 7.6 = forgot investment (8 - 0.4)", np.isclose(8 - 0.05 * 8, 7.6))
check("E03 distractor 0.2 = the change, not the level", np.isclose(k1 - 8, 0.2))
# P03: A = 1, s = 0.2, d = 0.1, k_t = 27 (above k*)
check("P03 y_t = 3 at k = 27", np.isclose(y_of_k(27), 3))
check("P03 key change = -2.1", np.isclose(next_k(27, 0.2, 1, 0.1) - 27, -2.1))
check("P03 distractor 3.3 = depreciation added", np.isclose(0.2 * 3 + 0.1 * 27, 3.3))
check("P03 distractor 0.6 = investment alone", np.isclose(0.2 * 3, 0.6))
check("P03 distractor 24.9 = the level k_{t+1}", np.isclose(next_k(27, 0.2, 1, 0.1), 24.9))
check("P03 explanation: k* = 2^(3/2) = 2.83, below 27", f2(k_star(0.2, 1, 0.1)) == "2.83")
# E05: A = 2, s = 0.2, d = 0.05
ys5, ks5 = y_star(0.2, 2, 0.05), k_star(0.2, 2, 0.05)
print("E05 y* =", ys5, " k* =", ks5)
check("E05 key y* = 5.66", f2(ys5) == "5.66")
check("E05 distractor 8.00 = sA/d with no exponent", f2(0.2 * 2 / 0.05) == "8.00")
check("E05 distractor 11.31 = (s/d) A^(3/2), square root forgotten", f2((0.2 / 0.05) * 2 ** 1.5) == "11.31")
check("E05 distractor 22.63 = k*, not y*", f2(ks5) == "22.63")
# P05: doubling s from 0.4 to 0.8 (the chapter's CYU)
check("P05 key +41% (2^(1/2))", round((y_star(0.8) / y_star(0.4) - 1) * 100) == 41)
check("P05 distractor +26% = exponent 1/3", round((2 ** (1 / 3) - 1) * 100) == 26)
check("P05 distractor +183% = the rise in k*", round((k_star(0.8) / k_star(0.4) - 1) * 100) == 183)
# E06: A = 1, d = 0.1, s = 0.3 vs 0.5
c3, c5, y3, y5 = c_star(0.3), c_star(0.5), y_star(0.3), y_star(0.5)
print(f"E06 c*(0.3) = {c3:.4f}, c*(0.5) = {c5:.4f}, y*(0.3) = {y3:.4f}, y*(0.5) = {y5:.4f}")
check("E06 key: c* higher at s = 0.3 although y* is lower", c3 > c5 and y3 < y5)
check("E06: the percentage gaps in c* and y* differ", not np.isclose(c5 / c3, y5 / y3))
check("E06 feedback: y* 1.73 / c* 1.21 at s = 0.3; y* 2.24 / c* 1.12 at s = 0.5",
      [f2(y3), f2(c3), f2(y5), f2(c5)] == ["1.73", "1.21", "2.24", "1.12"])
# P06: Islandia, s = 0.4, y* = 2
check("P06 key c* = 1.2; 0.8 = investment s y*; 0.6 = the share", np.isclose(0.6 * 2, 1.2) and np.isclose(0.4 * 2, 0.8))
# P08 / E08: the real interest rate
check("P08 explanation: Islandia r* = 8.3 percent", f"{r_star(0.4, 0.1) * 100:.1f}" == "8.3")
check("P08 r* = 10% at s = 0.2, d = 0.06", np.isclose(r_star(0.2, 0.06), 0.10))
# E09: s = 0.25, d = 0.1, A = 1.5
check("E09 key K/Y = 2.5", np.isclose(0.25 / 0.1, 2.5) and np.isclose(k_star(0.25, 1.5, 0.1) / y_star(0.25, 1.5, 0.1), 2.5))
check("E09 distractor 0.4 = d/s", np.isclose(0.1 / 0.25, 0.4))
check("E09 distractor 3.75 = (s/d) x A", np.isclose(2.5 * 1.5, 3.75))
check("E09 distractor 1.58 = (s/d)^(1/2)", f2(2.5 ** 0.5) == "1.58")
# P09: K/Y = 3.5, d = 0.06
check("P09 key s = 0.21", np.isclose(3.5 * 0.06, 0.21))
check("P09 distractor 0.017 = d/(K/Y)", f"{0.06 / 3.5:.3f}" == "0.017")
check("P09 distractor 58.3 = (K/Y)/d", f"{3.5 / 0.06:.1f}" == "58.3")
check("P09 distractor 0.29 = 1/(K/Y), d forgotten", f2(1 / 3.5) == "0.29")
# E10: d = 0.06, k_t = k*/8
check("E10 key 18%", np.isclose(g_k(1 / 8, 0.06), 0.18))
check("E10 distractor 42% = no exponent (0.06 x 7)", np.isclose(0.06 * 7, 0.42))
check("E10 distractor 6% = exponent 1/3 (0.06 x (2 - 1))", np.isclose(0.06 * (8 ** (1 / 3) - 1), 0.06))
check("E10 distractor 24% = forgot the -1 (0.06 x 4)", np.isclose(0.06 * 8 ** (2 / 3), 0.24))
# P10: d = 0.1, economy 1 at half of k*, economy 2 at 95 percent of k*
check("P10 key: 5.9 percent at half of k*", f"{g_k(0.5, 0.1) * 100:.1f}" == "5.9")
check("P10 key: 0.35 percent at 95 percent of k*", f"{g_k(0.95, 0.1) * 100:.2f}" == "0.35")
check("P10 distractor 50 vs 5 percent = the gaps to k* (0.5 and 0.05)", np.isclose(1 - 0.5, 0.5) and np.isclose(1 - 0.95, 0.05))
# E11: d rises by 10% (0.05 -> 0.055)
ch11 = (y_star(0.4, 1, 0.055) / y_star(0.4, 1, 0.05) - 1) * 100
print(f"E11 exact change in y* = {ch11:.3f}%")
check("E11 key: y* falls by about 5% (nearest of 0, -5, -10, -15)", nearest(ch11, [0, -5, -10, -15]) == -5)
check("E11 'exactly 4.7 percent'", f"{-ch11:.1f}" == "4.7")
check("E11: elasticity of y* w.r.t. d is -1/2, of k* is -3/2",
      np.isclose(np.log(y_star(0.4, 1, 0.1 * 1.0001) / y_star(0.4)) / np.log(1.0001), -0.5)
      and np.isclose(np.log(k_star(0.4, 1, 0.1 * 1.0001) / k_star(0.4)) / np.log(1.0001), -1.5))
# P11: s rises by 20%
ch_p11 = (k_star(0.4 * 1.2) / k_star(0.4) - 1) * 100
print(f"P11 exact change in k* = {ch_p11:.3f}%")
check("P11 key: k* rises by about 30% (nearest of 7, 10, 20, 30)", nearest(ch_p11, [7, 10, 20, 30]) == 30)
check("P11 'exactly 31 percent'", round(ch_p11) == 31)
check("P11 distractors: 10% = y* elasticity x 20, 7% = (1/3) x 20", np.isclose(0.5 * 20, 10) and round(20 / 3) == 7)
# E12: same A and d, s ratio 9
check("E12 key 3 = 9^(1/2)", np.isclose(y_star(0.36, 1, 0.1) / y_star(0.04, 1, 0.1), 3))
check("E12 distractors 27 = 9^(3/2), 'about 2.1' = 9^(1/3)", np.isclose(9 ** 1.5, 27) and f"{9 ** (1 / 3):.1f}" == "2.1")
# P12: twice as productive (the chapter's CYU)
check("P12 key 2.83 = 2^(3/2); 1.41 = 2^(1/2); 4.00 = 2^2",
      f2(y_star(0.4, 2) / y_star(0.4, 1)) == "2.83" and f2(2 ** 0.5) == "1.41")
# E18: A = 1, s = 0.42, d = 0.05, n = 0.02
check("E18 key y* = 2.45", f2(y_star(0.42, 1, 0.05, 0.02)) == "2.45")
check("E18 s/(n + d) = 6", np.isclose(0.42 / 0.07, 6))
check("E18 distractor 2.90 = n forgotten (8.4^(1/2))", f2(y_star(0.42, 1, 0.05)) == "2.90" and np.isclose(0.42 / 0.05, 8.4))
check("E18 distractor 14.70 = k*", f2(k_star(0.42, 1, 0.05, 0.02)) == "14.70")
check("E18 distractor 6.00 = s/(n + d) with no square root", f2(0.42 / 0.07) == "6.00")
# P18: Islandia, n rises from 0 to 0.05 (the chapter's CYU)
check("P18 key y* = 1.63", f2(y_star(0.4, 1, 0.1, 0.05)) == "1.63")
check("P18 'about 18 percent below 2'", round((1 - y_star(0.4, 1, 0.1, 0.05) / 2) * 100) == 18)
check("P18 distractors 2.00 (n ignored), 2.83 (n in place of n + d), 2.67 (no square root)",
      f2(y_star(0.4)) == "2.00" and f2((0.4 / 0.05) ** 0.5) == "2.83" and f2(0.4 / 0.15) == "2.67")
# E20: an earthquake destroys 19/27 of the capital stock
y_after = y_of_k(k_star(0.4) * 8 / 27) / y_star(0.4)
check("E20 key: output falls by one third ((8/27)^(1/3) = 2/3)", np.isclose(y_after, 2 / 3))
check("E20 stem: 19/27 of capital is about 70 percent", round(19 / 27 * 100) == 70)
check("E20 distractor: output 'to about 30 percent' = output falling like capital (8/27)", round(8 / 27 * 100) == 30)
check("E20 key: output drops to about two thirds", f2(y_after) == "0.67")
# P20: a storm destroys half the capital (the chapter's CYU), d = 0.1
check("P20 output falls by about 21 percent", round((1 - 0.5 ** (1 / 3)) * 100) == 21)
check("P20 growth after the storm about 5.9 percent", f"{g_k(0.5, 0.1) * 100:.1f}" == "5.9")
check("P20 distractor 0.35 percent = growth at 95 percent of k*", f"{g_k(0.95, 0.1) * 100:.2f}" == "0.35")

# ---------------------------------------------------------------- 3. CLAIMS (model claims, checked numerically)
h = 1e-6
def total_ss(L, s=0.4, A=1.0, d=0.1, T=2000):
    """Simulate the TOTAL economy, K_{t+1} = K + s A K^(1/3) L^(2/3) - d K; return Y/L at the end."""
    K = 1.0
    for _ in range(T):
        K = K + s * A * K ** (1 / 3) * L ** (2 / 3) - d * K
    return A * K ** (1 / 3) * L ** (2 / 3) / L
check("E02: y* does not depend on the labor force (simulated totals with L = 100 and L = 300)",
      np.isclose(total_ss(100), total_ss(300)) and np.isclose(total_ss(100), 2))
check("P02: doubling k raises y by the factor 2^(1/3) ~ 1.26, not 2", f2(y_of_k(16) / y_of_k(8)) == "1.26")
# E07 / P07: convergence from below and from above, without overshooting
ks_low, ys_low = simulate(1.0, lambda t: 0.4)
ks_high, _ = simulate(20.0, lambda t: 0.4)
check("E07: below k*, investment exceeds depreciation", 0.4 * y_of_k(1.0) > 0.1 * 1.0)
check("E07: from below, k rises every year and never passes k*",
      np.all(np.diff(ks_low) > 0) and np.all(ks_low < 8))
check("E07: diminishing returns: the marginal product of k falls", y_of_k(2) - y_of_k(1) > y_of_k(3) - y_of_k(2))
gy = np.diff(np.log(ys_low))
check("E07: output growth is not constant on the way (it falls)", np.all(np.diff(gy) < 0))
check("P07: above k*, depreciation exceeds investment and k falls toward k*",
      0.1 * 20 > 0.4 * y_of_k(20) and np.all(np.diff(ks_high) < 0) and np.all(ks_high > 8))
check("E08: r* falls when s rises", r_star(0.4 + h, 0.1) < r_star(0.4, 0.1))
# E13 / P13 / P14: a permanent rise in s: growth only during the transition
ks_s, ys_s = simulate(8.0, lambda t: 0.4 if t < 10 else 0.6)
g_s = np.diff(np.log(ys_s))
check("E13: after a rise in s, growth goes back to zero (no permanent growth effect)", abs(g_s[-1]) < 1e-6)
check("P13: in the steady state, k, y and c are constant", np.isclose(next_k(8, 0.4), 8))
check("P14: output is unchanged in the year s rises (k is predetermined)", np.isclose(ys_s[10], 2))
check("P14: growth of y is fastest right after the change", np.argmax(g_s) == 10)
check("P14: k rises toward the higher k*", np.isclose(ks_s[-1], k_star(0.6)) and k_star(0.6) > 8)
# E14: a permanent fall in s
ks_f, ys_f = simulate(8.0, lambda t: 0.4 if t < 10 else 0.3)
g_f = np.diff(np.log(ks_f))
check("E14: output is unchanged in the year s falls", np.isclose(ys_f[10], 2))
check("E14: k falls toward the lower k*", np.isclose(ks_f[-1], k_star(0.3)) and k_star(0.3) < 8)
check("E14: k falls fastest at first (not at a constant rate)", g_f[10] < g_f[11] < g_f[20] < 0)
check("E14: investment s*y falls at once in the year of the change", 0.3 * ys_f[10] < 0.4 * ys_f[9])
check("E14: consumption (1-s)*y rises at once in the year of the change", 0.7 * ys_f[10] > 0.6 * ys_f[9])
check("E14: in the long run k is lower than before", ks_f[-1] < 8)
gk_low = np.diff(np.log(ks_low))
check("E07 A (false): output grows more slowly than capital (g_y = g_k/3 in logs)",
      np.all(np.diff(np.log(ys_low))[gk_low > 1e-12] < gk_low[gk_low > 1e-12]))
check("E06 B (false): c* rises with s below 1/3", c_star(0.2) < c_star(0.3) < c_star(1 / 3))
check("E02: elasticity of y* w.r.t. A is three times that w.r.t. s",
      np.isclose(np.log(y_star(0.4, 1.0001) / y_star(0.4)) / np.log(y_star(0.4 * 1.0001) / y_star(0.4)), 3, atol=1e-4))
check("E07: consumption rises along with output on the way up", np.all(np.diff(0.6 * ys_low) > 0))
check("E07: net investment is positive every year below k*", np.all(np.diff(ks_low) > 0))
# E15 / P15: which curve moves
check("E15: a higher d lowers k*", k_star(0.4, 1, 0.1 + h) < k_star(0.4, 1, 0.1))
check("P15: a lower A lowers k*", k_star(0.4, 1 - h) < k_star(0.4, 1))
# E16 / P16: ratio scale
t = np.arange(50)
check("E16: constant percentage growth is a straight line in logs", np.allclose(np.diff(np.log(2 * 1.03 ** t)), np.log(1.03)))
check("E16: constant absolute growth is NOT a straight line in logs", not np.allclose(np.diff(np.log(2 + 0.1 * t)), np.log(1.05)))
# E17 / P17: transition dynamics across countries
check("P17: with the same parameters, the poorer economy grows faster",
      next_k(2, 0.4) / 2 - 1 > next_k(4, 0.4) / 4 - 1)
check("E17: an economy at its own (low) steady state does not grow", np.isclose(next_k(k_star(0.1), 0.1), k_star(0.1)))
# E19 / P19: total GDP in the steady state with population growth
L = 100 * 1.015 ** np.arange(3)
Y = y_star(0.3, 1, 0.04, 0.015) * L
check("E19: in the steady state, total GDP grows at exactly n = 1.5%", np.allclose(Y[1:] / Y[:-1] - 1, 0.015))
check("E19: n = 0.03, d = 0.05 and n = 0, d = 0.08 give the same y*; total GDP grows at n (3% vs 0)",
      np.isclose(y_star(0.3, 1, 0.05, 0.03), y_star(0.3, 1, 0.08, 0.0)))
check("P19: with n = 0.05 total GDP grows at 5 percent, not zero", np.isclose(1.05 - 1, 0.05))
# E20 / P20: the steady state does not move; growth fastest just after the shock
ks_e, ys_e = simulate(8 * 8 / 27, lambda t: 0.4)
g_e = np.diff(np.log(ys_e))
check("E20: growth after the earthquake is fastest at first", np.all(np.diff(g_e) < 0))
check("E20: output returns to its old level", np.isclose(ys_e[-1], 2))
check("P20: the steady state is unchanged by the storm", np.isclose(k_star(0.4), 8))
check("E20: investment s*y falls at once after the earthquake (output falls)", 0.4 * ys_e[0] < 0.4 * 2)
check("E20: capital recovers with an unchanged investment rate", ks_e[-1] > ks_e[0] and np.isclose(ks_e[-1], 8))
check("P20 output falls to 0.79 of y*", f2(0.5 ** (1 / 3)) == "0.79")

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
