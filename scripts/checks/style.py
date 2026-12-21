"""Prose linter for the hard writing rules, plus soft tripwires, on chapter sources.

Usage:  python scripts/checks/style.py [src/chNN-slug.qmd ...]   (default: every src/*.qmd)

Hard rules checked (exit 1 on violation):
  H1  one sentence per physical line
  H2  no em dashes (U+2014 or " -- ") in prose
  H3  no contractions
  H4  no possessive apostrophe on a common noun (a capitalized word, which is
      usually a name, and a few fixed terms are allowed)
  H5  every paragraph has at least three sentences, with the exemptions below

Warnings (reported, exit 0):
  W1  a line longer than 30 words
  W3  count of [PENDING] placeholders (must reach zero before publishing)

The chapter source is Quarto Markdown, read by scripts/checks/qmd.py: code
cells, math, headings, tables and HTML are not prose and are not checked.
H5 does not apply to the short pieces a book is made of: callouts, list
items, hints and solutions in <details>, quotations, source notes, "Your
turn" prompts, and a lead-in that runs into a code cell, a list, a table, an
image or a callout. Anything else that is genuinely short says so on the line
before it, with a reason:

    <!-- style: allow-short-paragraph the chapter ends on one sentence by design -->

A waiver with no reason is itself a hard violation.

Numbers typed in prose are the business of scripts/checks/prose_numbers.py.

The checker is a heuristic: it flags candidates for a human to confirm, and a
clean run is necessary, not sufficient. A named human still reads the prose.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qmd  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ABBREV = ("et al.", "e.g.", "i.e.", "vs.", "cf.", "Fig.", "Figs.", "No.", "St.",
          "approx.", "Eq.", "Sec.", "Ch.", "p.", "pp.", "U.S.", "U.K.")
CONTRACTIONS = re.compile(
    r"\b(?:doesn't|don't|isn't|aren't|can't|won't|wouldn't|it's|"
    r"that's|there's|we're|we've|they're|hasn't|haven't|didn't|couldn't|"
    r"shouldn't|let's|what's|who's|you're|you've|you'll|we'll|i'm|i've|"
    r"wasn't|weren't|here's)\b", re.IGNORECASE)
POSSESSIVE_OK = ("Moran", "Student", "Pearson", "Spearman", "Kendall")
MIN_SENTENCES = 3


# An abbreviation matches only as a whole word, so the "p." of page never takes
# the full stop of "step." or "group." (issue #24).
ABBREV_RE = re.compile("|".join(r"(?<![A-Za-z])" + re.escape(a) for a in ABBREV))


def protect_abbrev(text: str) -> str:
    """Hide the periods of known abbreviations from the sentence splitter."""
    return ABBREV_RE.sub(lambda m: m.group(0).replace(".", "\u2024"), text)


def count_sentences(text: str) -> int:
    """Count sentence terminators in already-stripped, abbreviation-safe text.

    A period only ends a sentence when whitespace or the end of the text
    follows it, so the decimal point of 0.55 is not counted."""
    return len(re.findall(r"[.!?][\"')\]]*(?=\s|$)", text))


def line_problems(line: qmd.Line) -> tuple[list[str], list[str]]:
    hard, warn = [], []
    plain = line.text
    probe = protect_abbrev(plain)
    body = probe.rstrip()[:-1] if probe.rstrip() else probe
    if re.search(r"[.!?]['\")]*\s+[A-Z(]", body):
        hard.append("H1 two sentences on one line")
    if "\u2014" in line.raw or re.search(r"\s--\s", line.raw):
        hard.append("H2 em dash in prose")
    # H1 and W1 read the line without its run-in head, which is a label; the
    # word rules read everything, because a label is still prose a reader sees.
    if CONTRACTIONS.search(line.full):
        hard.append("H3 contraction")
    for m in re.finditer(r"([A-Za-z]+)'s\b", line.full):
        word = m.group(1)
        if word[0].islower() and word not in POSSESSIVE_OK:
            hard.append(f"H4 possessive on common noun ({word}'s)")
    words = len(probe.split())
    if words > 30:
        warn.append(f"W1 line has {words} words")
    return hard, warn


def paragraph_problems(par: qmd.Paragraph) -> list[str]:
    if par.waiver is not None:
        return [] if par.waiver else ["H5 allow-short-paragraph waiver without a reason"]
    if par.exempt():
        return []
    n = count_sentences(protect_abbrev(par.text))
    if n < MIN_SENTENCES:
        return [f"H5 paragraph has {n} sentence(s), fewer than {MIN_SENTENCES}"]
    return []


def check_file(path: Path) -> tuple[int, int]:
    lines, paras = qmd.read(path)
    hard = warn = 0
    for line in lines:
        if line.kind == "heading":
            continue
        h, w = line_problems(line)
        for msg in h + w:
            print(f"{path}:{line.n}: {msg}")
        hard, warn = hard + len(h), warn + len(w)
    for par in paras:
        for msg in paragraph_problems(par):
            print(f"{path}:{par.lines[0].n}: {msg}")
            hard += 1
    pend = sum(line.raw.count("[PENDING") for line in lines)
    if pend:
        print(f"{path}: W3 {pend} [PENDING] placeholder(s) remain")
        warn += pend
    return hard, warn


def main(argv: list[str]) -> int:
    flags = [a for a in argv if a.startswith("-")]
    if flags:
        print(f"unknown option(s): {' '.join(flags)}", file=sys.stderr)
        print("usage: style.py [FILE ...]   (default: every src/*.qmd)", file=sys.stderr)
        return 2
    files = [Path(a) for a in argv] or sorted((ROOT / "src").glob("*.qmd"))
    if not files:
        print("SKIP style (no chapter source under src/)")
        return 0
    hard = warn = 0
    for f in files:
        if not f.exists():
            print(f"{f}: missing", file=sys.stderr)
            return 2
        h, w = check_file(f)
        hard += h
        warn += w
    print(f"style check: {len(files)} file(s), {hard} hard violations, {warn} warnings.")
    return 1 if hard else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
