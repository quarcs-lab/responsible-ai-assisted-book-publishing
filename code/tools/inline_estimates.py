"""Replace `tables/estimates.tex` macros in the shipped .tex with their values.

Late in a revision the manuscript is easier to hand-edit when it carries literal
numbers instead of macros, because a human can read a sentence in the source and
see what it claims. The guarantee that a macro cannot disagree with the pipeline
is then replaced by a provenance comment on every line this script edits:

    ... the slope is 0.42 and then 0.17, ...  % src: betaMain=0.42, betaLate=0.17

`scripts/checks/inlined_numbers.py` reads those comments back and fails when a
number in the prose no longer matches `tables/estimates.tex`, which is what
makes the substitution auditable rather than a hand-typed number.

Run it four ways:

    .venv/bin/python code/tools/inline_estimates.py             # substitute / refresh
    .venv/bin/python code/tools/inline_estimates.py --dry-run   # show a diff, write nothing
    .venv/bin/python code/tools/inline_estimates.py --check     # verify, change nothing

The script is idempotent. On a line that already carries `% src:` it does not
substitute again; it re-reads the recorded macros and, if `03_analyze.py` has
since produced a different value, rewrites the number in place. It refuses to
touch a line whose prose no longer holds the recorded value, because that means
the number was hand-edited and a machine cannot tell which of the two is meant.

Two guards keep the tool from writing something it cannot vouch for. It refuses
to run when `tables/estimates.tex` is older than the built panel, since the
macros would then predate the data. And a target document that does not exist
yet is skipped with a message rather than being treated as an error.
"""
from __future__ import annotations

import difflib
import re
import subprocess
import sys
from pathlib import Path

# Paths are spelled out here rather than imported from code/config.py on
# purpose. config.py redirects every path onto the synthetic tree when its
# fixture switch is set, and this tool edits the real shipped manuscript; a fixture run
# must never be able to rewrite the paper with fixture numbers.
ROOT = Path(__file__).resolve().parents[2]
ESTIMATES = ROOT / "tables" / "estimates.tex"
PANEL = ROOT / "data" / "derived" / "panel.parquet"
CHECKER = ROOT / "scripts" / "checks" / "inlined_numbers.py"
TARGETS = ("manuscript.tex", "appendix.tex")

SRC_TAG = "% src: "
# A value may itself hold a comma ("SDG 16, SDG 15 and SDG 10"), so a pair
# ends only where the next one starts: a comma, then a macro name and "=".
PAIR_SEP = re.compile(r", (?=[A-Za-z]+=)")
DEFINITION = re.compile(r"^\\newcommand\{\\([A-Za-z]+)\}\{(.*)\}\s*$")
# Only an unescaped % opens a comment; \% is a literal percent sign.
COMMENT = re.compile(r"(?<!\\)%")


def value_pattern(value: str) -> re.Pattern[str]:
    """Match `value` only where it is a whole number, not part of a longer one.

    A block length of 6 would otherwise be found inside 1,637 and 2016. A period
    or comma continues a number only when a digit follows it, so a value ending
    a sentence ("1.80.") or preceding a clause ("2024,") still matches."""
    return re.compile(r"(?<!\d)(?<![\d][.,])" + re.escape(value)
                      + r"(?!\d)(?![.,]\d)")


def check_freshness() -> None:
    """Refuse to work from macros that predate the data they summarise.

    `data/derived/` is git-ignored, so the panel is often absent on a clean
    checkout; that is not staleness and the guard stands down."""
    if not ESTIMATES.exists():
        sys.exit(f"inline_estimates: {ESTIMATES} does not exist -> run "
                 f"code/03_analyze.py first.")
    if PANEL.exists() and ESTIMATES.stat().st_mtime < PANEL.stat().st_mtime:
        sys.exit(f"inline_estimates: {ESTIMATES.name} is older than "
                 f"{PANEL.name} -> the macros predate the panel. Re-run "
                 f"code/03_analyze.py before inlining anything.")


def read_macros() -> dict[str, str]:
    macros = {}
    for line in ESTIMATES.read_text().splitlines():
        m = DEFINITION.match(line)
        if m:
            macros[m.group(1)] = m.group(2)
    if not macros:
        sys.exit(f"inline_estimates: no macros found in {ESTIMATES} -> refusing "
                 "to rewrite anything.")
    return macros


def split_annotation(raw: str) -> tuple[str, list[tuple[str, str]] | None]:
    """Split a source line into its prose and its recorded (macro, value) pairs.

    Returns (prose, None) for a line this script has not annotated."""
    idx = raw.find(SRC_TAG)
    if idx < 0:
        return raw, None
    pairs = [(n, v) for n, v in
             (p.split("=", 1) for p in PAIR_SEP.split(raw[idx + len(SRC_TAG):])
              if "=" in p)]
    return raw[:idx].rstrip(), pairs


def substitute(prose: str,
               macros: dict[str, str]) -> tuple[str, list[tuple[str, str]]]:
    """Expand every estimates.tex macro in `prose`, recording what was expanded.

    `\\macro{}` loses its empty group as well, so the substitution leaves the
    spacing the author would have typed. Longest name first, so `\\betaPooled`
    can never eat the front of `\\betaPooledFull`."""
    used: list[tuple[str, str]] = []
    names = sorted(macros, key=len, reverse=True)
    pattern = re.compile(r"\\(" + "|".join(names) + r")(?![A-Za-z])(\{\})?")

    def repl(m: re.Match[str]) -> str:
        used.append((m.group(1), macros[m.group(1)]))
        return macros[m.group(1)]

    return pattern.sub(repl, prose), used


def refresh(prose: str, pairs: list[tuple[str, str]], macros: dict[str, str],
            where: str) -> tuple[str, list[tuple[str, str]]]:
    """Rewrite an already-inlined line when the pipeline has moved a number.

    Walks the recorded macros in the order they appear on the line, so two
    macros that happen to share a value stay matched to their own occurrence."""
    out, cursor, current = prose, 0, []
    for name, recorded in pairs:
        if name not in macros:
            sys.exit(f"{where}: % src: names {name}, which no longer exists in "
                     f"{ESTIMATES.name} -> fix the annotation by hand.")
        m = value_pattern(recorded).search(out, cursor)
        if not m:
            sys.exit(f"{where}: recorded {name}={recorded} is not in the prose "
                     "-> the line was hand-edited; reconcile it by hand.")
        new = macros[name]
        out = out[:m.start()] + new + out[m.end():]
        cursor = m.start() + len(new)
        current.append((name, new))
    return out, current


def process(path: Path, macros: dict[str, str]) -> tuple[str, int, int]:
    """Return the rewritten text, lines newly inlined, and lines refreshed."""
    lines, inlined, refreshed = [], 0, 0
    for i, raw in enumerate(path.read_text().splitlines(), 1):
        where = f"{path.name}:{i}"
        # A whole-line comment is documentation, not annotated prose: the file
        # headers describe the `% src:` format and must not be parsed as it.
        if raw.lstrip().startswith("%"):
            lines.append(raw)
            continue
        prose, pairs = split_annotation(raw)
        if pairs is not None:
            new_prose, used = refresh(prose, pairs, macros, where)
            if new_prose != prose:
                refreshed += 1
            prose = new_prose
        else:
            # A line whose own comment is not ours (the preamble carries a few)
            # is left alone: appending a second comment would be ambiguous.
            if COMMENT.search(raw):
                lines.append(raw)
                continue
            prose, used = substitute(prose, macros)
            if not used:
                lines.append(raw)
                continue
            inlined += 1
        lines.append(f"{prose}  {SRC_TAG}"
                     + ", ".join(f"{n}={v}" for n, v in used))
    return "\n".join(lines) + "\n", inlined, refreshed


def main(argv: list[str]) -> int:
    if "--check" in argv:
        # One implementation of "does the prose still match the pipeline", so
        # the tool and the CI gate can never disagree.
        check_freshness()
        return subprocess.call([sys.executable, str(CHECKER)])
    dry = "--dry-run" in argv
    check_freshness()
    macros = read_macros()
    for name in TARGETS:
        path = ROOT / name
        if not path.exists():
            # The documents are written later than the pipeline, and a target
            # that is not there yet is not a failure.
            print(f"{name}: not present, skipped")
            continue
        before = path.read_text()
        text, inlined, refreshed = process(path, macros)
        changed = text != before
        if changed and not dry:
            path.write_text(text)
        if dry and changed:
            sys.stdout.writelines(difflib.unified_diff(
                before.splitlines(keepends=True), text.splitlines(keepends=True),
                fromfile=f"a/{name}", tofile=f"b/{name}"))
        suffix = "" if changed else " (no change)"
        if dry:
            suffix += " [dry run, nothing written]"
        print(f"{name}: {inlined} lines inlined, {refreshed} refreshed{suffix}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
