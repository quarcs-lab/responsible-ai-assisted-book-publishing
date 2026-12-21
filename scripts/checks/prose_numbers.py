"""Gate: no number is typed into chapter prose by hand.

Usage:  python scripts/checks/prose_numbers.py [--bib references.bib] [src/chNN-slug.qmd ...]
        (default: every src/*.qmd, and references.bib at the root)

A number a reader sees in a chapter either comes from code or from a source.
A computed number belongs in a code cell that prints the sentence around it,
so the saved output of the notebook is the only place the number is written
and the freshness gate proves it is current. A constant quoted from a source
(a dataset version, an official statistic) may be typed, on a line that cites
the source. Every other digit in prose is a number typed by hand, which this
gate refuses (D-0006).

  N1  a digit typed in prose (headings, lists, callouts, hints and quotations
      included), outside the allowlist below
  N2  a number set alone in a code span, such as `0.42`, which hides a typed
      number from N1
  N3  a `<!-- num: cited KEY -->` waiver whose KEY is not in references.bib

Allowed without a waiver, because none of them is a result:
  - years and decades: 1929, 2008-2009, the 1970s, 2009's
  - references: Chapter 5, Fig. 3, Figs. 2 and 3, Section 5.2, Eq. 4,
    Appendix A.2, Problem 3, Part II, Step 2, Table 1, Box 1, Case 2, Check 5, p. 14,
    and a numbered equation in parentheses, (1) or (12a)
  - a name that carries a digit: G7, COVID-19, CO2, 3D, Q1, a version tag v2,
    and the rule of 70 (or 72), the name of a rule of thumb
  - the number of a list item or of a run-in head, **3. Capital.**, and a
    leading section number in a heading
  - a century: the 20th century
  - anything in inline or display math, in code, in a link address and in a
    citation, which this gate does not read

A cited constant is allowed on a line that cites its source with [@key] or
@key, or that ends with `<!-- num: cited KEY -->`. The bibliography gate
checks that a cited key exists, and N3 checks the key of a waiver.

Math is not read, because equations and the parameter values of a model
belong there. That leaves a hole: a result typed as $0.42$ passes. A human
reviewer reads math that holds a decimal, and the checklist of the pull
request says so.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qmd  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
BIB = ROOT / "references.bib"

REF_WORDS = (r"Chapters?|Ch\.|Sections?|Sec\.|Figures?|Figs?\.|Tables?|Equations?|Eqs?\.|"
             r"Appendix|Appendices|Problems?|Parts?|Steps?|Box|Boxes|Exercises?|Questions?|"
             r"Cases?|Checks?|Rules?|Assumptions?|Lessons?|Weeks?|Units?|Modules?|Notebooks?|Slides?|"
             r"Lectures?|Quiz|Panels?|pp?\.|pages?|Level|Stage|Gate|Model|Example|Activity|"
             r"Option|Version|Issue|Decision|Item")
NUM_REF = r"(?:[A-Z]\.?)?\d+(?:\.\d+)*[a-z]?|[A-Z]\b|[IVX]+\b"
ALLOWED = [
    # references: "Chapter 5", "Figs. 2 and 3", "Sections 5.2-5.4", "Appendix A.2"
    re.compile(rf"\b(?:{REF_WORDS})\s+(?:{NUM_REF})"
               rf"(?:\s*(?:,|and|or|to|-|\u2013)\s*(?:{NUM_REF}))*", re.I),
    # an equation number in parentheses: (1), (12a)
    re.compile(r"\(\d{1,2}[a-z]?\)"),
    # years and decades, alone or as a range: 1929, 2008-2009, 1970s, 2009's
    # (a digit, or a separator followed by a digit, on either side makes it a
    # quantity such as 1,950 or 2008.5, and a % sign makes it a share)
    re.compile(r"(?<!\d)(?<!\d[.,])(?:1[0-9]{3}|20[0-9]{2})(?:s|'s)?"
               r"(?:\s*[-\u2013]\s*(?:1[0-9]{3}|20[0-9]{2}|[0-9]{2}))?(?![\d%])(?![.,]\d)"),
    # a name that carries a digit: G7, COVID-19, CO2, 3D, Q1, v2
    re.compile(r"\b(?=[A-Za-z0-9-]*[A-Za-z])(?=[A-Za-z0-9-]*\d)[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*\b"),
    # the rule of 70 (or 72): a rule of thumb named by its constant
    re.compile(r"\brule of 7[02]\b", re.I),
    # a century
    re.compile(r"\b\d{1,2}(?:st|nd|rd|th)\s+century", re.I),
]
LEADING_ENUM = re.compile(r"^\s*\d+(?:\.\d+)*[.)]?(?=\s|$)")
DIGIT = re.compile(r"\d[\d,.]*")
CODE_NUMBER = re.compile(r"`\s*[-+\u2212]?[\d][\d,.]*\s*%?\s*`")
WAIVER = re.compile(r"<!--\s*num:\s*cited\s+([^\s>]+)\s*-->")
BIB_KEY = re.compile(r"@[A-Za-z]+\s*\{\s*([^,\s}]+)\s*,")


def bib_keys(bib: Path) -> set[str]:
    return set(BIB_KEY.findall(bib.read_text())) if bib.exists() else set()


def typed_numbers(text: str) -> list[str]:
    """The digits of a prose line that the allowlist does not cover."""
    for pattern in ALLOWED:
        text = pattern.sub(" ", text)
    return [m.group(0).rstrip(".,") for m in DIGIT.finditer(text)]


def check_file(path: Path, keys: set[str]) -> int:
    lines, _ = qmd.read(path)
    errors = 0
    for line in lines:
        raw = line.raw
        for m in CODE_NUMBER.finditer(raw):
            print(f"{path}:{line.n}: N2 number in a code span: {m.group(0)}")
            errors += 1
        waiver = WAIVER.search(raw)
        if waiver and waiver.group(1) not in keys:
            print(f"{path}:{line.n}: N3 waiver cites {waiver.group(1)}, "
                  f"which is not in references.bib")
            errors += 1
        if waiver or "CITE" in line.full:
            continue
        head = LEADING_ENUM.sub(" ", line.head)
        text = LEADING_ENUM.sub(" ", line.text) if line.kind == "heading" else line.text
        for number in typed_numbers(f"{head} {text}"):
            print(f"{path}:{line.n}: N1 number typed in prose: {number}")
            errors += 1
    return errors


def main(argv: list[str]) -> int:
    bib = BIB
    if "--bib" in argv:
        i = argv.index("--bib")
        if i + 1 >= len(argv):
            print("usage: prose_numbers.py [--bib FILE] [FILE ...]", file=sys.stderr)
            return 2
        bib = Path(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    flags = [a for a in argv if a.startswith("-")]
    if flags:
        print(f"unknown option(s): {' '.join(flags)}", file=sys.stderr)
        print("usage: prose_numbers.py [--bib FILE] [FILE ...]", file=sys.stderr)
        return 2
    files = [Path(a) for a in argv] or sorted((ROOT / "src").glob("*.qmd"))
    if not files:
        print("SKIP prose numbers (no chapter source under src/)")
        return 0
    keys = bib_keys(bib)
    errors = 0
    for f in files:
        if not f.exists():
            print(f"{f}: missing", file=sys.stderr)
            return 2
        errors += check_file(f, keys)
    print(f"prose numbers: {len(files)} file(s), {errors} number(s) typed by hand.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
