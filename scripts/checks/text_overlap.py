"""Gate (copyright guard): no chapter repeats a long run of words from the source text.

Usage:  python scripts/checks/text_overlap.py [--root DIR] [--min N]

It runs only when `companion_guard.enabled` is true in book.yml. A book that
follows a copyrighted textbook must say things in its own words, and this
gate finds where it does not: every run of N or more words (10 by default)
that a chapter source shares verbatim with the text of the source chapter.

The source text is kept in vault/<slug>.txt (or .md or .tex), one file per
chapter, in the git-ignored vault/ folder: it is someone else's copyrighted
work, so it never enters the repository and CI never sees it. Where vault/ is
empty the gate prints SKIP, which is what CI always prints, so this gate
protects the book only on a machine that holds the source text.

  T1  a run of N+ words shared with the source chapter (exit 1)

Code, math, link addresses and quotations are not compared: a quotation in
quotation marks or in a block quote, with its citation, is how a book uses
someone's exact words. Rewrite any other run in your own words; a chapter
title or a standard definition is best quoted and cited.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code"))
SUFFIXES = (".txt", ".md", ".tex")
USAGE = "usage: python scripts/checks/text_overlap.py [--root DIR] [--min N]"


def words(text: str, ours: bool = False) -> list[str]:
    """Lower-case words of prose: code, math, commands and link addresses removed."""
    text = re.sub(r"^(```|~~~).*?^\1[^\n]*$", " ", text, flags=re.S | re.M)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = text.replace("\\$", " dollars ")
    text = re.sub(r"\$\$.*?\$\$", " ", text, flags=re.S)
    text = re.sub(r"\$[^$]*\$", " ", text)
    text = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?", " ", text)
    if ours:
        text = re.sub(r"^>.*$", " ", text, flags=re.M)               # block quotes
        text = re.sub(r"\u201c[^\u201d]*\u201d|\"[^\"\n]*\"", " ", text)  # quotations
    text = text.replace("\u2019", "'")
    return re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower())


def shared_runs(ours: list[str], theirs: list[str], n: int) -> list[str]:
    grams = {tuple(theirs[i:i + n]) for i in range(len(theirs) - n + 1)}
    runs, i = [], 0
    while i < len(ours) - n + 1:
        if tuple(ours[i:i + n]) in grams:
            j = i + n
            while j < len(ours) and tuple(ours[j - n + 1:j + 1]) in grams:
                j += 1
            runs.append(" ".join(ours[i:j]))
            i = j
        else:
            i += 1
    return runs


def main(argv: list[str]) -> int:
    root, n = ROOT, 10
    args = list(argv)
    try:
        while args:
            flag = args.pop(0)
            if flag == "--root":
                root = Path(args.pop(0)).resolve()
            elif flag == "--min":
                n = int(args.pop(0))
            else:
                raise ValueError(flag)
    except (IndexError, ValueError):
        print(USAGE, file=sys.stderr)
        return 2
    from book import BookError, load
    try:
        book = load(root / "book.yml", root)
    except BookError as exc:
        print(f"text overlap: book.yml does not load:\n{exc}")
        return 1
    if not book.guard.enabled:
        print("SKIP text overlap (companion_guard is off in book.yml)")
        return 0
    vault = root / "vault"
    if not (vault.is_dir() and any(p.suffix in SUFFIXES for p in vault.iterdir())):
        print("SKIP text overlap (vault/ holds no source text on this machine)")
        return 0
    errors = compared = 0
    for slug in book.slugs():
        source = next((vault / f"{slug}{s}" for s in SUFFIXES if (vault / f"{slug}{s}").exists()), None)
        if source is None:
            print(f"text overlap: no source text for {slug} in vault/, not compared")
            continue
        compared += 1
        for run in shared_runs(words((root / "src" / f"{slug}.qmd").read_text(), ours=True),
                               words(source.read_text()), n):
            print(f"src/{slug}.qmd: T1 ({len(run.split())} words) {run}")
            errors += 1
    print(f"text overlap: {compared} chapter(s) compared, {errors} shared run(s) of {n}+ words.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
