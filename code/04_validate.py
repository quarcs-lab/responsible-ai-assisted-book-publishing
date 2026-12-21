"""Stage 04: hard gates on the executed notebooks; exit 1 on any failure.

    python code/04_validate.py [--root DIR]

For every chapter of book.yml:

  A. notebooks/<slug>.ipynb exists and is a valid notebook;
  B. every code cell ran, in order, and no output is an error;
  C. no output holds the home folder of the machine that executed it, which
     would publish a private path (and usually means a traceback slipped in);
  D. its freshness record matches the files as they are now (code/freshness.py);
  F. it holds exactly the cells its source builds to (code/chapters.py build),
     outputs aside, so neither prose nor code can be edited in the notebook.

And for the folder as a whole:

  E. no notebook in notebooks/ is missing from the table of contents, so a
     renamed or removed chapter cannot linger on the website.

Every failure is listed, not only the first. The same freshness rule runs in
CI as a prose gate, without executing anything.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chapters as CH  # noqa: E402
import freshness as F  # noqa: E402
import nbformat  # noqa: E402
import notebook as NB  # noqa: E402

USAGE = "usage: python code/04_validate.py [--root DIR]"


def output_text(out) -> str:
    parts = [out.get("text", ""), out.get("evalue", "")]
    parts += [v if isinstance(v, str) else "".join(v) if isinstance(v, list) else ""
              for v in out.get("data", {}).values()]
    return "\n".join(str(p) for p in parts)


def check_notebook(root: Path, book, slug: str, home: str) -> list[str]:
    path = CH.notebook(root, slug)
    if not path.exists():
        return [f"A {slug}: notebooks/{slug}.ipynb does not exist; run code/run_all.py"]
    try:
        nb = nbformat.read(path, as_version=4)
        nbformat.validate(nb)
    except Exception as exc:    # a broken file of any kind is one finding
        return [f"A {slug}: not a valid notebook ({type(exc).__name__}: {exc})"[:300]]
    problems = []
    counts = [c.get("execution_count") for c in nb.cells if c.cell_type == "code"]
    if any(n is None for n in counts):
        problems.append(f"B {slug}: {counts.count(None)} code cell(s) never ran")
    elif counts != list(range(1, len(counts) + 1)):
        problems.append(f"B {slug}: the cells ran out of order {counts}")
    for cell in nb.cells:
        for out in cell.get("outputs", []):
            if out.get("output_type") == "error":
                problems.append(f"B {slug}: cell {cell.get('id')} ends in {out.get('ename')}")
            if home and home in output_text(out):
                problems.append(f"C {slug}: cell {cell.get('id')} prints a path under {home}")
    problems += [f"D {slug}: stale, {why}" for why in F.stale(root, book, slug, nb)]
    try:
        problems += [f"F {slug}: {why}" for why in NB.differences(CH.build(root, book, slug), nb)]
    except NB.BuildError as exc:
        problems.append(f"F {slug}: src/{slug}.qmd does not build ({exc})")
    return problems


def validate(root: Path, home: str | None = None) -> list[str]:
    book = CH.load(root)
    home = str(Path.home()) if home is None else home
    problems = []
    for slug in book.slugs():
        problems += check_notebook(root, book, slug, home)
    folder = root / "notebooks"
    if folder.is_dir():
        for path in sorted(folder.glob("*.ipynb")):
            if path.stem not in book.slugs():
                problems.append(f"E notebooks/{path.name} is not a chapter of book.yml; "
                                "remove it or list it in the table of contents")
    return problems


def main(argv: list[str]) -> int:
    root, rest = CH.cli(argv, USAGE)
    if rest:
        sys.exit(USAGE)
    problems = validate(root)
    n = len(CH.load(root).slugs())
    if problems:
        print(f"04_validate: {len(problems)} failure(s) in {n} chapter(s):")
        for p in problems:
            print(f"  FAIL {p}")
        return 1
    print(f"04_validate: {n} chapter(s), every notebook executed, clean and fresh.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
