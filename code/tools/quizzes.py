"""The tools of the write-quiz skill: size a quiz, lay out its bank, check it (issue #27).

    .venv/bin/python code/tools/quizzes.py inspect 5 [--table]   # scope, units, sizing and mixes, as JSON
    .venv/bin/python code/tools/quizzes.py inspect all --table   # one line per chapter
    .venv/bin/python code/tools/quizzes.py format 5              # the house layout, ids renumbered P01.., E01..
    .venv/bin/python code/tools/quizzes.py check 5               # problems, warnings, leak hints, fact-check

A chapter is named by its number (5), its folder name (ch05) or its slug, and
`all` names every chapter of book.yml. This file is outside the pipeline: the
pipeline builds the pages (stage 05) and the merge gate checks the banks
(scripts/checks/quizzes.py). These tools help an author while writing:

  inspect  reads src/<slug>.qmd and sizes the quiz with the formula of the
           skill: units = learning goals + thematic ## sections + "Check your
           understanding" boxes + "Key result" boxes, rounded up to a multiple
           of 5 and held to 20-40 items per set; 1.5 minutes per item, rounded
           up to 5; pass at 80 percent. It also lists what the quiz may draw on.
  format   rewrites companions/quizzes/banks/chNN.json in one layout, one
           option per line, and numbers the ids in display order, so items can
           be added, moved or removed freely while editing.
  check    prints what the gate prints for one bank, and the leak hints the
           gate leaves out, which an author reads one by one.

Ported from inspect_chapter.py, format_bank.py and build_quiz.py --check of the
write-quiz skill of macro102 (v2.1), with the paths and the book from book.yml.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
ROOT = CODE.parent
sys.path.insert(0, str(CODE))
import book as B  # noqa: E402
import chapters as CH  # noqa: E402
import quiz  # noqa: E402

USAGE = ("usage: quizzes.py inspect <chapters> [--table] | format <chapter> | check <chapter>\n"
         "       <chapters>: 5, ch05, a slug, 3-7, 2,4,7-9 or all")
NOT_THEMATIC = ("Learning goals", "Model overview", "Model in code", "Concluding remarks", "Practice problems")


# --------------------------------------------------------------------------- choosing chapters
def select(book: B.Book, args: list[str]) -> list[str]:
    """The chapter slugs named by the arguments, in reading order; appendices have no quiz."""
    chapters = [s for s in book.slugs() if CH.nn(s).startswith("ch")]
    by_number = {int(CH.label(s)): s for s in chapters}
    wanted: set[str] = set()
    for arg in ",".join(args).split(","):
        arg = arg.strip().lower()
        if not arg:
            continue
        if arg == "all":
            wanted.update(chapters)
        elif arg in chapters:
            wanted.add(arg)
        elif re.fullmatch(r"(ch)?\d+", arg):
            n = int(arg.removeprefix("ch"))
            if n not in by_number:
                raise SystemExit(f"quizzes: book.yml has no chapter {n}")
            wanted.add(by_number[n])
        elif m := re.fullmatch(r"(\d+)-(\d+)", arg):
            wanted.update(s for n, s in by_number.items() if int(m.group(1)) <= n <= int(m.group(2)))
        else:
            raise SystemExit(f"quizzes: {arg!r} names no chapter\n{USAGE}")
    if not wanted:
        raise SystemExit(f"quizzes: no chapter selected\n{USAGE}")
    return [s for s in chapters if s in wanted]


# --------------------------------------------------------------------------- inspect
def ceil5(x: float) -> int:
    return int(math.ceil(x / 5.0) * 5)


def size_quiz(units: int) -> tuple[int, int]:
    n_items = min(quiz.MAX_ITEMS, max(quiz.MIN_ITEMS, ceil5(units)))
    return n_items, quiz.expected_minutes(n_items)


def type_mix(n: int) -> dict:
    tf, multi = round(0.20 * n), round(0.17 * n)
    return {"single": n - tf - multi, "multi": multi, "tf": tf}


def difficulty_mix(n: int) -> dict:
    recall, understanding = round(0.15 * n), round(0.35 * n)
    return {"recall": recall, "understanding": understanding, "application": n - recall - understanding}


def h2_sections(lines: list[str]) -> list[tuple[str, int, int]]:
    """(title, first line, last line) of every '## ' heading outside code (lines from 1)."""
    heads, fenced = [], False
    for i, line in enumerate(lines, start=1):
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and line.startswith("## "):
            heads.append((line[3:].strip(), i))
    return [(t, a, (heads[k + 1][1] - 1) if k + 1 < len(heads) else len(lines)) for k, (t, a) in enumerate(heads)]


def code_cells(lines: list[str]) -> list[tuple[int, int]]:
    cells, start = [], None
    for i, line in enumerate(lines, start=1):
        if line.startswith("```"):
            if start is None:
                start = i
            else:
                cells.append((start, i))
                start = None
    return cells


def callouts(lines: list[str], title_re: str) -> list[tuple[str, int, int]]:
    """(title, first line, last line) of the fenced divs whose title matches title_re."""
    out = []
    for i, line in enumerate(lines, start=1):
        m = re.match(r'^(:{3,})\s*\{[^}]*title="([^"]*)"', line)
        if not m or not re.match(title_re, m.group(2)):
            continue
        end = next((j for j in range(i + 1, len(lines) + 1) if lines[j - 1].strip() == m.group(1)), len(lines))
        out.append((m.group(2), i, end))
    return out


def learning_goals(lines: list[str], sections) -> list[str]:
    sec = next((s for s in sections if s[0] == "Learning goals"), None)
    goals: list[str] = []
    for line in lines[sec[1]:sec[2]] if sec else []:
        if line.startswith("- "):
            goals.append(line[2:].strip())
        elif goals and line.startswith("  ") and line.strip():
            goals[-1] += " " + line.strip()
    return goals


def practice_problems(lines: list[str], sections) -> list[dict]:
    sec = next((s for s in sections if s[0] == "Practice problems"), None)
    out, group = [], None
    for i in range(sec[1], sec[2] + 1) if sec else []:
        line = lines[i - 1]
        if line.startswith("### "):
            group = line[4:].strip()
        if m := re.match(r"^\*\*(Problem \d+[^*]*)\*\*", line):
            out.append({"line": i, "group": group, "title": m.group(1).strip()})
    return out


def inspect(root: Path, slug: str) -> dict:
    source = CH.source(root, slug)
    lines = source.read_text(encoding="utf-8").splitlines()
    sections = h2_sections(lines)
    thematic = [s for s in sections if s[0] not in NOT_THEMATIC]
    goals = learning_goals(lines, sections)
    cyu = callouts(lines, r"Check your understanding")
    key_results = callouts(lines, r"Key result")
    units = len(goals) + len(thematic) + len(cyu) + len(key_results)
    n_items, minutes = size_quiz(units)
    code = next((s for s in sections if s[0] == "Model in code"), None)
    excluded = [{"what": "## Model in code", "first_line": code[1], "last_line": code[2]}] if code else []
    cells = [c for c in code_cells(lines) if not (code and code[1] <= c[0] <= code[2])]
    excluded.append({"what": f"{len(cells)} code cells outside Model in code (skip them)",
                     "ranges": " ".join(f"{a}-{b}" for a, b in cells)})
    nn = CH.nn(slug)
    return {
        "chapter": nn[2:], "slug": slug, "source": source.relative_to(root).as_posix(),
        "title": quiz.chapter_title(source), "lines": len(lines),
        "scope": {"in_scope": "every line except the excluded ranges", "excluded": excluded},
        "counts": {"learning_goals": len(goals), "thematic_sections": len(thematic),
                   "check_your_understanding": len(cyu), "key_results": len(key_results)},
        "units": units,
        "sizing": {"n_items": n_items, "minutes": minutes, "pass_pct": quiz.PASS_PCT},
        "type_mix": type_mix(n_items), "difficulty_mix": difficulty_mix(n_items),
        "sections": [{"title": t, "first_line": a, "last_line": b} for t, a, b in sections],
        "thematic_sections": [t for t, _, _ in thematic],
        "learning_goals": goals,
        "check_your_understanding": [{"first_line": a, "last_line": b} for _, a, b in cyu],
        "key_results": [{"title": t, "first_line": a, "last_line": b} for t, a, b in key_results],
        "practice_problems": practice_problems(lines, sections),
        "existing": {"bank": quiz.bank_path(root, nn).is_file(), "factcheck": quiz.check_path(root, nn).is_file(),
                     "page": (root / "build" / "companions" / quiz.page_name(nn)).is_file()},
    }


def table_row(info: dict) -> str:
    c, s = info["counts"], info["sizing"]
    return (f"ch{info['chapter']}  units={info['units']:>2} (lg {c['learning_goals']}, sec {c['thematic_sections']}, "
            f"cyu {c['check_your_understanding']}, kr {c['key_results']}) -> {s['n_items']} items, {s['minutes']} min"
            f"{'  [bank exists]' if info['existing']['bank'] else ''}")


# --------------------------------------------------------------------------- format
def _j(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def item_block(it: dict) -> str:
    opts = ",\n".join(f'        {{"text": {_j(o["text"])}, "correct": {_j(o["correct"])}, '
                      f'"feedback": {_j(o["feedback"])}}}' for o in it["options"])
    return ("    {\n"
            f'      "id": {_j(it["id"])},\n      "type": {_j(it["type"])},\n      "concept": {_j(it["concept"])},\n'
            f'      "stem": {_j(it["stem"])},\n      "options": [\n{opts}\n      ],\n'
            f'      "explanation": {_j(it["explanation"])}\n    }}')


def dumps(bank: dict) -> str:
    """The house layout of a bank; the same bank always gives the same text."""
    meta = ",\n".join(f"    {_j(k)}: {_j(v)}" for k, v in bank["meta"].items())
    return ('{\n  "meta": {\n' + meta + "\n  },\n"
            + '  "practice": [\n' + ",\n".join(item_block(i) for i in bank["practice"]) + "\n  ],\n"
            + '  "exam": [\n' + ",\n".join(item_block(i) for i in bank["exam"]) + "\n  ]\n}\n")


def renumber(bank: dict) -> dict:
    for set_name, prefix in (("practice", "P"), ("exam", "E")):
        for k, item in enumerate(bank[set_name], 1):
            item["id"] = f"{prefix}{k:02d}"
    return bank


# --------------------------------------------------------------------------- main
def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("inspect", "format", "check"):
        print(USAGE, file=sys.stderr)
        return 2
    command, rest = argv[0], argv[1:]
    table = "--table" in rest
    rest = [a for a in rest if a != "--table"]
    if (table and command != "inspect") or any(a.startswith("-") for a in rest) or not rest:
        print(USAGE, file=sys.stderr)
        return 2
    book = B.load(ROOT / "book.yml", root=ROOT)
    slugs = select(book, rest)
    if command != "inspect" and len(slugs) != 1:
        print(f"quizzes: {command} works on one chapter at a time\n{USAGE}", file=sys.stderr)
        return 2
    if command == "inspect":
        for slug in slugs:
            info = inspect(ROOT, slug)
            print(table_row(info) if table else json.dumps(info, indent=2, ensure_ascii=False))
        return 0
    slug = slugs[0]
    nn = CH.nn(slug)
    path = quiz.bank_path(ROOT, nn)
    if not path.is_file():
        print(f"quizzes: there is no bank {path.relative_to(ROOT)}", file=sys.stderr)
        return 1
    if command == "format":
        try:
            bank = renumber(quiz.load(path))
            text = dumps(bank)
        except (ValueError, KeyError, TypeError) as exc:
            print(f"quizzes: cannot lay out {path.name}: {exc}", file=sys.stderr)
            return 1
        json.loads(text)
        path.write_text(text, encoding="utf-8")
        print(f"formatted {path.relative_to(ROOT)} ({len(bank['practice'])} practice, {len(bank['exam'])} exam)")
        return 0
    # check
    try:
        bank = quiz.load(path)
    except ValueError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 1
    problems = quiz.problems(ROOT, book, path, bank)
    if problems:
        print(f"ERROR {path.relative_to(ROOT)} has {len(problems)} problem(s):", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1
    print(f"Bank OK: {path.relative_to(ROOT)}")
    print("\n".join(quiz.summarize(bank)))
    warns, hints = quiz.cue_warnings(bank), quiz.cue_hints(bank)
    for w in warns:
        print(f"  WARN {w}")
    print(f"  cue warnings: {len(warns)}")
    for h in hints:
        print(f"  HINT {h}")
    print(f"  leak hints: {len(hints)} (read each; not blocking)")
    check = quiz.check_path(ROOT, nn)
    if not check.is_file():
        print(f"ERROR no fact-check {check.relative_to(ROOT)}", file=sys.stderr)
        return 1
    done = subprocess.run([sys.executable, "-I", str(check)], cwd=ROOT, capture_output=True, text=True)
    lines = done.stdout.strip().splitlines()
    print(f"  fact-check: {lines[-1] if lines else 'printed nothing'}")
    if done.returncode != 0:
        print(done.stdout + done.stderr, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
