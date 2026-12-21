"""Gate: every chapter data folder has notes, and the notes name every file in it (issue #19).

Usage:  python scripts/checks/data_notes.py [--root DIR]

A chapter reads its data from data/<nn>/ (data/ch05/, data/appA/), the folder
that stage 06 copies into the public site. The README.md of that folder is
where a reader learns what a file holds and where it came from, so:

  D1  every chapter data folder has a README.md
  D2  the README names every other file of the folder, by its path from the
      folder (`fig5-3.csv`, or `raw/prices.csv` for a file in a subfolder)

A file is named when its path appears in the README as a word of its own: in
backticks, in a link or in plain text. The gate checks that the notes are
there, never that they are right; a reviewer reads them.

A book with no chapter data folder prints SKIP, so a run over nothing never
reads as a clean result.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDER = re.compile(r"ch\d{2}|app[A-Z]")
IGNORED = {".DS_Store", "README.md"}
USAGE = "usage: python scripts/checks/data_notes.py [--root DIR]"


def folders(root: Path) -> list[Path]:
    data = root / "data"
    if not data.is_dir():
        return []
    return sorted(p for p in data.iterdir() if p.is_dir() and FOLDER.fullmatch(p.name))


def problems(folder: Path) -> list[str]:
    readme = folder / "README.md"
    if not readme.is_file():
        return ["D1 the folder has no README.md"]
    notes = readme.read_text(errors="replace")
    found = []
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder).as_posix()
        if not path.is_file() or path.name in IGNORED or "__pycache__" in path.parts:
            continue
        # a word of its own: values.csv in "values.csv." or `values.csv`, never in values.csv.bak
        if not re.search(r"(?<![\w./-])" + re.escape(rel) + r"(?![\w/-]|\.\w)", notes):
            found.append(f"D2 {rel} is not named in README.md")
    return found


def main(argv: list[str]) -> int:
    root = ROOT
    if argv[:1] == ["--root"] and len(argv) == 2:
        root = Path(argv[1]).resolve()
    elif argv:
        print(USAGE, file=sys.stderr)
        return 2
    dirs = folders(root)
    if not dirs:
        print("SKIP data notes (no chapter data folder under data/)")
        return 0
    errors = 0
    for folder in dirs:
        for problem in problems(folder):
            print(f"data/{folder.name}: {problem}")
            errors += 1
    print(f"data notes: {len(dirs)} folder(s), {errors} problem(s).")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
