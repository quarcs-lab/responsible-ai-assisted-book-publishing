#!/usr/bin/env python3
"""Fact-check for companions/quizzes/banks/ch01.json: every number and model claim in the bank.

Chapter 1, Introduction to Macroeconomics (source: src/ch01-introduction-to-macroeconomics.qmd).
Ported with its bank from the write-quiz skill of macro102, where both were written and reviewed;
only the paths, and the pointers into the chapter, changed. The merge gate runs it
(scripts/checks/quizzes.py).
The quiz quotes no real-data numbers; every number below is a measurement identity, a growth computation,
or a computation with the labor-market model.

Run (from the root of the repository):
    .venv/bin/python -I companions/quizzes/checks/ch01_factcheck.py      (exit 1 on any failure)
"""

import json
import math
import re
import sys
from pathlib import Path

import numpy as np

CHAPTER = "ch01"
QUIZZES = Path(__file__).resolve().parents[1]

checks: dict[str, bool] = {}


def check(label: str, ok: bool) -> None:
    checks[label] = bool(ok)


def f1(x: float) -> str:
    return f"{x:.1f}"


def nearest(value: float, options: list[float]) -> float:
    return min(options, key=lambda v: abs(v - value))


# ---------------------------------------------------------------- 0. CHAPTER CONSTANTS
# Labor-market baseline (Key result: the equilibrium wage and employment): a = 2, l = 30, f = 60
A0, L0, F0 = 2.0, 30.0, 60.0
# Compound growth (Key result: compound growth): 2 percent for 100 years -> 7.2; rule of 70 at 2 percent -> 35
# (Key result: the average growth rate and the rule of 70)


# ---------------------------------------------------------------- 1. FACTS (the chapter's Key results)
def infl_factor(*rates_pct):
    """Step 1: P_T/P_0 = prod(1 + pi_t/100)."""
    return float(np.prod([1 + r / 100 for r in rates_pct]))


def e_of(p, u):
    """Equation (1): e = p (1 - u)."""
    return p * (1 - u)


def gap(Y, Ypot):
    """Equation (2): gap = 100 (Y/Ypot - 1)."""
    return 100 * (Y / Ypot - 1)


def grow(y0, g, t):
    """Equation (3): y_t = y0 (1 + g)^t."""
    return y0 * (1 + g) ** t


def avg_g(yT, y0, T):
    """Equation (4): g = (yT/y0)^(1/T) - 1."""
    return (yT / y0) ** (1 / T) - 1


def rule70(g_pct):
    """Equation (5): T_double ~ 70 / (100 g)."""
    return 70 / g_pct


def t_double(g):
    return math.log(2) / math.log(1 + g)


def w_star(a, l, f):
    """Equation (6)."""
    return (f - l) / (1 + a)


def L_star(a, l, f):
    """Equation (7)."""
    return (a * f + l) / (1 + a)


def outcomes(a, l, f, wmin=0.0):
    """Wage, employment, unemployment, hours supplied with a minimum wage (Extension)."""
    w = max(w_star(a, l, f), wmin)
    Ld = f - w
    Ls = a * w + l
    return w, Ld, Ls - Ld, Ls


ws0, Ls0 = w_star(A0, L0, F0), L_star(A0, L0, F0)
print(f"baseline w* = {ws0}, L* = {Ls0}")
check("baseline w* = 10, L* = 50 (Key result: the equilibrium wage and employment)", ws0 == 10 and Ls0 == 50)
check("chapter: 2% for 100 years -> 7.2 (Key result: compound growth)", f1(grow(1, 0.02, 100)) == "7.2")

# ---------------------------------------------------------------- 2. CHECKS (one per number in the bank)
# P02 / E02: growth of a ratio and factors of a ratio
check("P02 key: deficit share grows ~8 - 5 = 3% a year", abs((1.08 / 1.05 - 1) * 100 - 3) < 0.2)
check("P02 distractors: 13 (added), 1.6 (ratio 8/5), 40 (product)", 8 + 5 == 13 and f1(8 / 5) == "1.6" and 8 * 5 == 40)
check("E02 key: share factor 7/4 = 1.75", 7 / 4 == 1.75)
check("E02 distractors: 3 (7 - 4), 28 (7 x 4), 0.57 (4/7)", 7 - 4 == 3 and 7 * 4 == 28 and f"{4 / 7:.2f}" == "0.57")
# P03 / E03: inflation compounds
check("P03 key 21% (1.1 x 1.1); 20 added; 1 = cross term", round((infl_factor(10, 10) - 1) * 100, 6) == 21
      and round(0.1 * 0.1 * 100, 6) == 1)
check("E03 key 132% (1.45 x 1.6 = 2.32)", round((infl_factor(45, 60) - 1) * 100, 6) == 132)
check("E03 distractors: 105 added, 52.5 average, 27 cross term (0.45 x 0.6)",
      45 + 60 == 105 and (45 + 60) / 2 == 52.5 and round(0.45 * 0.60 * 100, 6) == 27)
# P04 / E04
check("P04: 300% inflation multiplies prices by 4, not 3", infl_factor(300) == 4)
check("E04: 5% inflation still raises the price level", infl_factor(5) > 1)
# P05 / E05: the labor force and the three ratios
E_, U_, Pop = 152, 8, 250
check("P05 key p = 160/250 = 64.0%", f1((E_ + U_) / Pop * 100) == "64.0")
check("P05 distractors: e = 60.8, u = 5.0, U/Pop = 3.2",
      f1(E_ / Pop * 100) == "60.8" and f1(U_ / (E_ + U_) * 100) == "5.0" and f1(U_ / Pop * 100) == "3.2")
E_, U_, Pop = 66, 6, 120
check("E05 counts add up (66 + 6 + 48 = 120)", 66 + 6 + 48 == 120)
check("E05 key u = 6/72 = 8.3%", f1(U_ / (E_ + U_) * 100) == "8.3")
check("E05 distractors: U/Pop 5.0, U/E 9.1, (U + out of LF)/Pop 45.0",
      f1(U_ / Pop * 100) == "5.0" and f1(U_ / E_ * 100) == "9.1" and f1((6 + 48) / 120 * 100) == "45.0")
# P06 / E06: equation (1)
check("P06 key e = 0.70 x 0.90 = 63%", round(e_of(0.70, 0.10) * 100, 6) == 63)
check("P06 distractors: 60 (p - u), 7 (p u), 77.8 (p/(1 - u))",
      70 - 10 == 60 and round(0.7 * 0.1 * 100, 6) == 7 and f1(70 / 0.9) == "77.8")
check("E06 key p = 62.4/0.96 = 65.0%", f1(62.4 / 0.96) == "65.0")
check("E06 distractors: 66.4 (e + u), 59.9 (e(1 - u)), 58.4 (e - u)",
      f1(62.4 + 4) == "66.4" and f1(62.4 * 0.96) == "59.9" and f1(62.4 - 4) == "58.4")
# P08 / E08: one input at a time
check("P08 key: e falls by p x 2 = 1.2 points", f1(0.6 * 2) == "1.2")
check("P08 distractors: 2.0, 0.8 ((1 - p) x 2), 3.3 (2/p)", f1(0.4 * 2) == "0.8" and f1(2 / 0.6) == "3.3")
d_e = (e_of(0.62, 0.06) - e_of(0.60, 0.06)) * 100
check("E08 key: e rises by (1 - u) x 2 = 1.88 ~ 1.9 points", f1(d_e) == "1.9")
check("E08 distractors: 2.0 (all find jobs), 0.1 (u x 2 = 0.12), 2.1 (2/(1 - u) = 2.13)",
      f1(0.06 * 2) == "0.1" and f1(2 / 0.94) == "2.1")
# P09 / E09: equation (2)
check("P09 key +5; distractors 50 (units), -5 (sign), 4.8 (divide by actual)",
      round(gap(1050, 1000), 6) == 5 and 1050 - 1000 == 50 and f1(100 * (1 - 1000 / 1050)) == "4.8")
check("E09 key -10", round(gap(540, 600), 6) == -10)
check("E09 distractors: -60 (units), -11.1 (divide by actual), 90 (ratio x 100)",
      540 - 600 == -60 and f1(100 * (1 - 600 / 540)) == "-11.1" and round(540 / 600 * 100, 6) == 90)
# P11 / E11: deficits as shares of GDP
check("P11 key: trade deficit (45 - 50)/250 = -2%", round((45 - 50) / 250 * 100, 6) == -2)
check("P11 distractors: 38 ((45 + 50)/250), -10 (-5/50)", round((45 + 50) / 250 * 100, 6) == 38 and round(-5 / 50 * 100, 6) == -10)
check("E11 key: budget deficit 9/360 = 2.5%", round((61 - 52) / 360 * 100, 6) == 2.5)
check("E11 distractors: 17.3 (9/52, revenue), 14.8 (9/61, spending), 16.9 (61/360, revenue ignored)",
      f1(9 / 52 * 100) == "17.3" and f1(9 / 61 * 100) == "14.8" and f1(61 / 360 * 100) == "16.9")
# P12 / E12: compound growth
check("P12 key: second-year rise 525 dollars", round(grow(10000, 0.05, 2) - grow(10000, 0.05, 1), 6) == 525)
check("P12 distractors: 500 (first year), 1,025 (two years), 1,000 (no compounding)",
      round(grow(10000, 0.05, 1) - 10000, 6) == 500 and round(grow(10000, 0.05, 2) - 10000, 6) == 1025)
check("E12 key 1.04^50 = 7.1", f1(grow(1, 0.04, 50)) == "7.1")
check("E12 distractors: 3.0 (1 + 0.04 x 50), 2.0 (0.04 x 50), 52.0 (1.04 x 50)",
      f1(1 + 0.04 * 50) == "3.0" and f1(0.04 * 50) == "2.0" and f1(1.04 * 50) == "52.0")
# P13 / E13
yy = grow(1000, 0.03, np.arange(60))
check("P13: constant growth is not a straight line in levels (the yearly increase grows)", np.all(np.diff(np.diff(yy)) > 0))
check("P13: it is a straight line in logs", np.allclose(np.diff(np.log(yy)), math.log(1.03)))
check("E13: doubling time 1,000 -> 2,000 equals 8,000 -> 16,000 at 3%",
      math.isclose(math.log(2000 / 1000) / math.log(1.03), math.log(16000 / 8000) / math.log(1.03)))
# P14 / E14: equation (4)
check("P14 key: 10^(1/100) - 1 = 2.3%", f1(avg_g(10, 1, 100) * 100) == "2.3")
check("P14 distractors: 9.0 ((10 - 1)/100), 10.0 (10/100), 7.0 (70/10)", f1(900 / 100) == "9.0" and f1(70 / 10) == "7.0")
check("E14 key: 4^(1/45) - 1 = 3.1%", f1(avg_g(12000, 3000, 45) * 100) == "3.1")
check("E14 distractors: 6.7 (300%/45), 1.6 (70/45: one doubling), 103.1 (forgot -1)",
      f1(300 / 45) == "6.7" and f1(70 / 45) == "1.6" and f1((12000 / 3000) ** (1 / 45) * 100) == "103.1")
check("E14 explanation: income quadruples (doubles twice) in 45 years", 12000 / 3000 == 4)
# P15 / E15: equation (5)
check("P15 key 23.3 (rule), exact 23.4", f1(rule70(3)) == "23.3" and f1(t_double(0.03)) == "23.4")
check("P15 distractors: 70 (rate 1%), 46.7 (140/3, quadrupling), 2,333 (70/0.03)",
      f1(140 / 3) == "46.7" and round(70 / 0.03) == 2333 and math.isclose(rule70(1), 70))
check("E15 key: 70/3.5 = 20, exact 20.1", rule70(3.5) == 20 and f1(t_double(0.035)) == "20.1")
check("E15 distractors: 29 (100/3.5), 245 (70 x 3.5), 0.2 (0.70/3.5)",
      round(100 / 3.5) == 29 and 70 * 3.5 == 245 and f1(0.70 / 3.5) == "0.2")
# P16: 1,000 -> 2,000 and 4,000 -> 8,000 are equal distances
check("P16: equal distances on a ratio scale", math.isclose(math.log(2000) - math.log(1000), math.log(8000) - math.log(4000)))
# P17 / E17: small differences add up
check("P17 key (1.02/1.01)^100 = 2.7; log gap 1 -> e = 2.72",
      f1((1.02 / 1.01) ** 100) == "2.7" and f"{math.e:.2f}" == "2.72")
check("P17 distractors: 7.2 (Islandia alone), 2.0, 3.6 (7.2/2)",
      f1(1.02 ** 100) == "7.2" and f1(1.02 ** 100 / (1 + 0.01 * 100)) == "3.6")
check("E17 key (1.032/1.012)^70 = 3.9", f1((1.032 / 1.012) ** 70) == "3.9")
check("E17: log gap per year ~0.02, total ~1.4", f1(70 * 0.02) == "1.4" and abs(math.log(1.032 / 1.012) - 0.02) < 0.001)
check("E17 distractors: 2.7 (3.2/1.2), 1.4 (log gap), 2.4 (1 + 1.4, no compounding)",
      f1(3.2 / 1.2) == "2.7" and f1(1 + 0.02 * 70) == "2.4")
check("E17: the log approximation (e^1.4 = 4.1) is not among the options and the exact value is nearest the key",
      nearest((1.032 / 1.012) ** 70, [3.9, 2.7, 1.4, 2.4]) == 3.9 and nearest(math.exp(1.4), [3.9, 2.7, 1.4, 2.4]) == 3.9)
# P20 / E20: equations (6) and (7)
check("P20 key: f = 63 -> w* = 11, L* = 52", w_star(2, 30, 63) == 11 and L_star(2, 30, 63) == 52)
check("P20 distractors: 33 = f - l (no division), 30 = f - 33", 63 - 30 == 33 and 63 - 33 == 30)
check("E20 key: L* = 33, w* = 17", L_star(1, 16, 50) == 33 and w_star(1, 16, 50) == 17)
check("E20 distractors: 66 (a f + l, no division), 34 (f - l read as employment), 17 (the wage)", 1 * 50 + 16 == 66 and 50 - 16 == 34)
check("E20: supply equals demand at w* = 17", 1 * 17 + 16 == 50 - 17 == 33)
# P22 / E22: shares of a shift
check("P22 key: l = 33 -> w* = 9, L* = 51", w_star(2, 33, 60) == 9 and L_star(2, 33, 60) == 51)
check("P22 distractors: 7 and 53 (full 3-hour moves)", 10 - 3 == 7 and 50 + 3 == 53)
check("E22 key: a = 4, f + 55 -> w* rises 11, L* rises 44",
      math.isclose(w_star(4, 0, 155) - w_star(4, 0, 100), 11) and math.isclose(L_star(4, 0, 155) - L_star(4, 0, 100), 44))
check("E22 distractors: 55 (full shift), 13.75 (55/4)", 55 / 4 == 13.75)
# P25 / E25: equation (8)
w, L, U, Ls = outcomes(2, 30, 60, 14)
check("P25 key: floor 14 -> L = 46, U = 12", (w, L, U) == (14, 46, 12))
check("P25 distractors: 58 hours offered, 4 = floor - w*", Ls == 58 and 14 - 10 == 4)
check("P25: U = (1 + a)(wmin - w*)", U == (1 + 2) * (14 - ws0))
w, L, U, Ls = outcomes(3, 14, 54, 12)
check("E25: w* = 10, floor binds", w_star(3, 14, 54) == 10)
check("E25 key U = 8; supply 50, demand 42", U == 8 and Ls == 50 and L == 42)
check("E25 distractors: 2 (wmin - w*), 6 (a x 2), 42 (employment)", 12 - 10 == 2 and 3 * 2 == 6)
# P26: floor of 12 at the baseline
w, L, U, Ls = outcomes(2, 30, 60, 12)
check("P26: w = 12, L = 48, hours offered 54, U = 6", (w, L, Ls, U) == (12, 48, 54, 6))
check("P26 distractor 2 = fall in employment", 50 - 48 == 2)
# P27 / E27: binding floor when a curve shifts
w1, L1, U1, _ = outcomes(2, 30, 60, 12)
w2, L2, U2, _ = outcomes(2, 35, 60, 12)
check("P27: l + 5 under a binding floor -> L unchanged, U + 5", w2 == 12 and L2 == L1 and U2 - U1 == 5)
check("P27 distractors 1.7 and 3.3: the no-floor shares of a 5-hour supply shift",
      f1(L_star(2, 35, 60) - L_star(2, 30, 60)) == "1.7" and f1(5 - 5 / 3) == "3.3")
w1, L1, U1, _ = outcomes(2, 30, 60, 14)
w2, L2, U2, _ = outcomes(2, 30, 69, 14)
check("E27: f + 9 under a binding floor (a = 2) -> U falls by 9", w2 == 14 and U1 - U2 == 9 and L2 - L1 == 9)
check("E27: the floor still binds after the shift (w* = 13 < 14)", w_star(2, 30, 69) < 14)
check("E27 distractors: 3 (9/(1 + a)), 27 ((1 + a) x 9)", 9 / 3 == 3 and 9 * 3 == 27)
# P30 / E30: catch-up
Tp = math.log(2) / (math.log(1.04) - math.log(1.02))
check("P30: relative income rises ~2% a year (1.04/1.02 = 1.0196)", f"{1.04 / 1.02:.4f}" == "1.0196")
check("P30 key: catch-up about 35 years (35.7 exact, 70/2 = 35)", f1(Tp) == "35.7" and 70 / 2 == 35)
check("P30 distractor: A's own doubling time ~18 years (70/4 = 17.5)", 70 / 4 == 17.5)
Te = math.log(4) / (math.log(1.056) - math.log(1.02))
check("E30 key: about 40 years (40.0 exact, 38.5 approx)", f1(Te) == "40.0" and f1(math.log(4) / 0.036) == "38.5")
check("E30 explanation: ln 4 = 1.39, speed 0.035", f"{math.log(4):.2f}" == "1.39" and f"{math.log(1.056) - math.log(1.02):.3f}" == "0.035")

# ---------------------------------------------------------------- 3. CLAIMS (model claims, checked numerically)
h = 1e-6
check("P07: with u fixed, e falls only if p falls", e_of(0.6 - h, 0.05) < e_of(0.6, 0.05))
check("P07 D: a labor force growing faster than population raises p, and so e", e_of(0.6 + h, 0.05) > e_of(0.6, 0.05))
pop, p = 1000, 0.6
LF = p * pop
E1, E2 = LF * (1 - 0.05), LF * (1 - 0.08)
check("E07: with pop and p fixed, a higher u lowers E and e; LF and out-of-LF unchanged",
      E2 < E1 and e_of(p, 0.08) < e_of(p, 0.05))
check("E07 D: with LF fixed, the number unemployed U = u LF rises", 0.08 * LF > 0.05 * LF)
check("E07: LF = p x Pop unchanged, so out-of-LF unchanged", math.isclose(LF, 600) and math.isclose(pop - LF, 400))
check("P10: the gap is positive when Y > Ypot", gap(1050, 1000) > 0)
check("E10: dividing Y and Ypot by population leaves the gap in percent unchanged",
      math.isclose(gap(540 / 7.0, 600 / 7.0), gap(540, 600)))
check("P07: with the population fixed, e falls with u fixed only if LF falls, so U = u LF falls",
      e_of(0.6 - h, 0.05) * 1000 < e_of(0.6, 0.05) * 1000 and 0.05 * (0.6 - h) * 1000 < 0.05 * 0.6 * 1000)
check("P16: 100 -> 150 and 1,000 -> 1,500 are equal distances on a ratio scale",
      math.isclose(math.log(150) - math.log(100), math.log(1500) - math.log(1000)))
for name, (a, l, f) in {"baseline": (A0, L0, F0), "E20": (1, 16, 50)}.items():
    check(f"P21 ({name}): a fall in f lowers w* and L*", w_star(a, l, f - h) < w_star(a, l, f) and L_star(a, l, f - h) < L_star(a, l, f))
    check(f"E21 ({name}): a fall in l raises w* and lowers L*", w_star(a, l - h, f) > w_star(a, l, f) and L_star(a, l - h, f) < L_star(a, l, f))
    check(f"E23 ({name}): a rise in a lowers w* but raises L*", w_star(a + h, l, f) < w_star(a, l, f) and L_star(a + h, l, f) > L_star(a, l, f))
    check(f"E23 ({name}): dL*/da = w*/(1 + a)", math.isclose((L_star(a + h, l, f) - L_star(a, l, f)) / h, w_star(a, l, f) / (1 + a), rel_tol=1e-4))
check("P23: supply at w = 0 is l whatever a is (pivot point)", all(a * 0 + L0 == L0 for a in (1, 2, 5)))
check("E24/P24: a floor at or below w* changes nothing",
      all(outcomes(A0, L0, F0, wm)[:3] == (10, 50, 0) for wm in (0, 5, 9.99, 10)))
check("E24: a floor above w* creates unemployment", outcomes(A0, L0, F0, 10.5)[2] > 0)
w, L, U, Ls = outcomes(A0, L0, F0, 13)
check("E26: with a binding floor, pay per hour rises, hours hired fall, supply exceeds demand",
      w > ws0 and L < Ls0 and U > 0 and Ls > ws0 * A0 + L0)
# P28 / E28: subsidy and fee as shifts of f
wgrid = np.linspace(0, 20, 21)
s_, t_ = 6.0, 4.0
check("P28: subsidy s: f - (w - s) = (f + s) - w at every wage", np.allclose(F0 - (wgrid - s_), (F0 + s_) - wgrid))
check("E28: fee t: f - (w + t) = (f - t) - w at every wage", np.allclose(F0 - (wgrid + t_), (F0 - t_) - wgrid))
# P30 / E30 claims
cC, cU = 1.0, 4.0
check("E30 A (false): the dollar gap widens in the first year", (cU * 1.02 - cC * 1.056) > (cU - cC))
ratio = [(cU * 1.02 ** t) / (cC * 1.056 ** t) for t in range(60)]
check("E30 B: the ratio R/H falls every year", np.all(np.diff(ratio) < 0))
T_double_rates = math.log(4) / (math.log(1.112) - math.log(1.04))
check("E30 D (false): doubling both rates roughly halves the catch-up time", T_double_rates < 0.6 * Te)
check("E30 E: a faster R (3%) lengthens catch-up", math.log(4) / (math.log(1.056) - math.log(1.03)) > Te)
check("P30 D (false): A does catch up", Tp > 0 and math.isfinite(Tp))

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
