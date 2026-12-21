"""Gate: every chapter has a committed notebook that ran cleanly and is fresh.

Usage:  python scripts/checks/notebooks.py [--root DIR]

CI never executes a notebook (D-0005). It reads the committed ones and applies
the rules of stage 04 (code/04_validate.py), which need no kernel:

  A  notebooks/<slug>.ipynb exists for every chapter of book.yml and is valid
  B  every code cell ran, in order, and no output is an error
  C  no output holds a home folder (/Users/<name>, /home/<name>, C:\\Users\\<name>)
  D  its freshness record matches the source, the token values, the data, the
     notebook lock and the pipeline code as they are now
  E  no notebook in notebooks/ is missing from the table of contents
  F  every cell is what the source builds to, outputs aside, so a sentence or
     a line of code edited in the notebook, rather than in src/, is refused

Rule C differs from stage 04, which looks for the home folder of the machine
it runs on. CI runs on another machine, so this gate looks for any home folder.

A stale notebook is fixed by running `python code/run_all.py` where the
notebook kernel exists, and committing what it changes, never by editing the
notebook or its record.
"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODE = ROOT / "code"
HOME = re.compile(r"/Users/[^/\s\"']+|/home/[^/\s\"']+|[A-Za-z]:\\\\?Users\\\\?[^\\\s\"']+")
USAGE = "usage: python scripts/checks/notebooks.py [--root DIR]"


def stage04():
    sys.path.insert(0, str(CODE))
    spec = importlib.util.spec_from_file_location("validate04", CODE / "04_validate.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def home_paths(root: Path, slugs: list[str], V) -> list[str]:
    """Rule C for any machine: an output that prints somebody's home folder."""
    import nbformat
    problems = []
    for slug in slugs:
        path = root / "notebooks" / f"{slug}.ipynb"
        if not path.exists():
            continue
        try:
            nb = nbformat.read(path, as_version=4)
        except Exception:       # rule A already reports a broken file
            continue
        for cell in nb.cells:
            for out in cell.get("outputs", []):
                m = HOME.search(V.output_text(out))
                if m:
                    problems.append(f"C {slug}: cell {cell.get('id')} prints a home folder ({m.group(0)})")
    return problems


def main(argv: list[str]) -> int:
    root = ROOT
    if argv[:1] == ["--root"] and len(argv) == 2:
        root = Path(argv[1]).resolve()
    elif argv:
        print(USAGE, file=sys.stderr)
        return 2
    V = stage04()
    from book import BookError
    try:
        slugs = V.CH.load(root).slugs()
    except BookError as exc:
        print(f"notebooks: book.yml does not load:\n{exc}")
        return 1
    folder = root / "notebooks"
    if not slugs and not (folder.is_dir() and any(folder.glob("*.ipynb"))):
        print("SKIP notebooks (no chapter in book.yml)")
        return 0
    problems = V.validate(root, home="") + home_paths(root, slugs, V)
    if problems:
        print(f"notebooks: {len(problems)} failure(s) in {len(slugs)} chapter(s):")
        for p in problems:
            print(f"  FAIL {p}")
        return 1
    print(f"notebooks: {len(slugs)} chapter(s), every notebook executed, clean and fresh.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
