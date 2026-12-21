"""Gate: every inlined number in the shipped .tex still matches the pipeline.

Usage:  python scripts/checks/inlined_numbers.py [manuscript.tex ...]

A late revision is easier to read when the manuscript carries literal numbers
rather than `tables/estimates.tex` macros, because a human can see what a
sentence claims without expanding anything. The price is that a literal cannot
disagree with the pipeline out loud, so each edited line records where its
numbers came from:

    ... the slope is 0.42 and then 0.17, ...  % src: betaMain=0.42, betaLate=0.17

This check reads those comments back and reports two kinds of failure:

  E1  the prose no longer holds the recorded value  (a hand-edit or a typo)
  E2  the recorded value is no longer what the pipeline computes, or names a
      macro that no longer exists  (re-run code/tools/inline_estimates.py)

Exit 1 on either. It is the replacement for the guarantee CLAUDE.md §8 gets for
free from macro expansion, so it runs as a hard gate in CI. A file that still
uses macros throughout is fine: it simply has no annotated lines to check.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ESTIMATES = ROOT / "tables" / "estimates.tex"
DOCS = ("manuscript.tex", "appendix.tex")
SRC_TAG = "% src: "
# A value may itself hold a comma ("SDG 16, SDG 15 and SDG 10"), so a pair
# ends only where the next one starts: a comma, then a macro name and "=".
PAIR_SEP = re.compile(r", (?=[A-Za-z]+=)")
DEFINITION = re.compile(r"^\\newcommand\{\\([A-Za-z]+)\}\{(.*)\}\s*$")


def value_pattern(value: str) -> re.Pattern[str]:
    """Match `value` only as a whole number: a recorded 6 must not be found
    inside 1,637 or 2016.

    A period or comma only continues a number when a digit follows it, so
    "2024," and "1.80." at the end of a sentence still match, while the 6 of
    "1,637" does not."""
    return re.compile(r"(?<!\d)(?<![\d][.,])" + re.escape(value)
                      + r"(?!\d)(?![.,]\d)")


def read_macros() -> dict[str, str]:
    macros = {}
    for line in ESTIMATES.read_text().splitlines():
        m = DEFINITION.match(line)
        if m:
            macros[m.group(1)] = m.group(2)
    return macros


def check_file(path: Path, macros: dict[str, str]) -> tuple[int, int]:
    """Return (annotated lines seen, failures reported)."""
    seen = fail = 0
    for i, raw in enumerate(path.read_text().splitlines(), 1):
        # A whole-line comment is documentation, not annotated prose: the file
        # headers describe the `% src:` format and must not be parsed as it.
        if raw.lstrip().startswith("%"):
            continue
        idx = raw.find(SRC_TAG)
        if idx < 0:
            continue
        seen += 1
        prose = raw[:idx]
        pairs = [p.split("=", 1) for p in PAIR_SEP.split(raw[idx + len(SRC_TAG):])
                 if "=" in p]
        # Scan left to right with a cursor so two macros sharing a value (the
        # between estimator can repeat across periods) match their own slot.
        cursor = 0
        for name, recorded in pairs:
            current = macros.get(name)
            if current is None:
                print(f"{path.name}:{i}: E2 % src: names {name}, which is not "
                      f"defined in {ESTIMATES.name}")
                fail += 1
                continue
            if current != recorded:
                print(f"{path.name}:{i}: E2 {name} is now {current}, prose was "
                      f"written against {recorded} -> re-run "
                      f"code/tools/inline_estimates.py")
                fail += 1
            m = value_pattern(recorded).search(prose, cursor)
            if not m:
                print(f"{path.name}:{i}: E1 recorded {name}={recorded} does not "
                      f"appear in the prose of this line")
                fail += 1
                continue
            cursor = m.end()
    return seen, fail


def main(argv: list[str]) -> int:
    # A file named on the command line must exist: the caller asked for it. The
    # default list is a guess about a repository whose documents may not be
    # written yet, so a missing one there is skipped out loud instead.
    named = [Path(a) for a in argv]
    files = named or [p for p in (ROOT / d for d in DOCS) if p.exists()]
    if not files:
        print("SKIP inlined numbers (no .tex document found)")
        return 0
    if not ESTIMATES.exists():
        print(f"inlined numbers: {ESTIMATES} does not exist -> cannot verify.",
              file=sys.stderr)
        return 2
    macros = read_macros()
    if not macros:
        print(f"inlined numbers: no macros in {ESTIMATES} -> cannot verify.",
              file=sys.stderr)
        return 2
    seen = fail = 0
    for f in files:
        if not f.exists():
            print(f"{f}: missing", file=sys.stderr)
            return 2
        s, x = check_file(f, macros)
        seen += s
        fail += x
    print(f"inlined numbers: {seen} annotated lines, {fail} mismatches.")
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
