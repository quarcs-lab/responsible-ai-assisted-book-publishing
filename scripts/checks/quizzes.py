"""Gate: every quiz bank is valid, its fact-check passes, and its chapter links it (issue #27).

Usage:  python scripts/checks/quizzes.py [--root DIR]

A chapter quiz is a bank, companions/quizzes/banks/chNN.json, and a script that
recomputes every number and model claim in it, companions/quizzes/checks/
chNN_factcheck.py. Stage 05 builds the quiz page from the bank. This gate runs
on every pull request, so a bank that would not build, or that quotes a number
its fact-check no longer confirms, never merges:

  Q1  the bank loads and has no problem: the schema of code/quiz.py, its
      chapter in book.yml, and the chapter title and book title it names
  Q2  the bank has its fact-check
  Q3  the fact-check exits 0; it runs in this interpreter, isolated (-I)
  Q4  a chapter that links its quiz ({{< book quiz_url >}}) has a bank
  Q5  a fact-check has its bank

The cue warnings of code/quiz.py (an unbalanced key, a key that is always the
longest option, and so on) are printed as WARN and never fail the gate: they
need a reader, and the write-quiz skill tells the author what to do with each.

A book with no bank and no quiz link prints SKIP, so a run over nothing never
reads as a clean result.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code"))
import book as B  # noqa: E402
import chapters as CH  # noqa: E402
import quiz  # noqa: E402

USAGE = "usage: python scripts/checks/quizzes.py [--root DIR]"
TIMEOUT = 300


def links_quiz(source: Path) -> bool:
    """True when a chapter source uses the token quiz_url."""
    return source.is_file() and any(m.group(1) == "quiz_url" for m in CH.TOKEN.finditer(source.read_text()))


def fact_check(root: Path, script: Path) -> tuple[bool, str]:
    """(passed, the last line it printed) for one fact-check, run from the root of the book."""
    try:
        done = subprocess.run([sys.executable, "-I", str(script)], cwd=root, capture_output=True,
                              text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return False, f"did not finish in {TIMEOUT} s"
    lines = (done.stdout + done.stderr).strip().splitlines()
    return done.returncode == 0, (lines[-1] if lines else "printed nothing")


def run(root: Path, book: B.Book) -> tuple[list[str], list[str], list[str]]:
    """(problems, warnings, passes) for every bank and every chapter of the book."""
    problems: list[str] = []
    warnings: list[str] = []
    passes: list[str] = []
    paths = quiz.banks(root)
    named = {p.stem for p in paths}
    for path in paths:
        where = f"{quiz.BANKS.as_posix()}/{path.name}"
        try:
            bank = quiz.load(path)
        except ValueError as exc:
            problems.append(f"Q1 {where}: {exc}")
            continue
        found = quiz.problems(root, book, path, bank)
        problems += [f"Q1 {where}: {p}" for p in found]
        if not found:
            warnings += [f"{where}: {w}" for w in quiz.cue_warnings(bank)]
        check = quiz.check_path(root, path.stem)
        if not check.is_file():
            problems.append(f"Q2 {where}: no fact-check {quiz.CHECKS.as_posix()}/{check.name}")
            continue
        ok, last = fact_check(root, check)
        if ok:
            passes.append(f"{check.name}: {last}")
        else:
            problems.append(f"Q3 {quiz.CHECKS.as_posix()}/{check.name} failed: {last}")
    checks = root / quiz.CHECKS
    for script in sorted(checks.glob("*_factcheck.py")) if checks.is_dir() else []:
        if script.name.removesuffix("_factcheck.py") not in named:
            problems.append(f"Q5 {quiz.CHECKS.as_posix()}/{script.name}: no bank "
                            f"{quiz.BANKS.as_posix()}/{script.name.removesuffix('_factcheck.py')}.json")
    for slug in book.slugs():
        if links_quiz(CH.source(root, slug)) and CH.nn(slug) not in named:
            problems.append(f"Q4 src/{slug}.qmd links its quiz, but there is no bank "
                            f"{quiz.BANKS.as_posix()}/{CH.nn(slug)}.json")
    return problems, warnings, passes


def main(argv: list[str]) -> int:
    root = ROOT
    if argv[:1] == ["--root"] and len(argv) == 2:
        root = Path(argv[1]).resolve()
    elif argv:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        book = B.load(root / "book.yml", root=root)
    except B.BookError as exc:
        print(exc, file=sys.stderr)
        return 1
    linked = [s for s in book.slugs() if links_quiz(CH.source(root, s))]
    has_checks = (root / quiz.CHECKS).is_dir() and any((root / quiz.CHECKS).glob("*_factcheck.py"))
    if not quiz.banks(root) and not linked and not has_checks:
        print("SKIP quizzes (no bank under companions/quizzes/banks/ and no chapter links a quiz)")
        return 0
    problems, warnings, passes = run(root, book)
    for line in passes:
        print(f"  fact-check {line}")
    for line in warnings:
        print(f"  WARN {line}")
    for line in problems:
        print(line)
    print(f"quizzes: {len(quiz.banks(root))} bank(s), {len(passes)} fact-check(s) passed, "
          f"{len(warnings)} warning(s), {len(problems)} problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
