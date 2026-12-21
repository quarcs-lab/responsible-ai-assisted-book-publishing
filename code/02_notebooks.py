"""Stage 02: write each chapter source out as a notebook, without outputs.

    python code/02_notebooks.py [--root DIR] [SLUG ...]

Reads src/<slug>.qmd, fills its tokens from book.yml (code/chapters.py), and
writes data/derived/notebooks/<slug>.ipynb, which stage 03 executes. The built
notebook records the hashes of its source and tokens, and stage 03 refuses one
that no longer matches them. It is git-ignored: only the executed notebook is
committed, so a rebuild that changes nothing leaves the repository untouched.
The format of a source is described in code/notebook.py.

With no SLUG it builds every chapter of book.yml. --root points it at another
book folder, which is how the tests run it on the fixture book.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chapters as CH  # noqa: E402
import freshness as F  # noqa: E402
import nbformat  # noqa: E402
import notebook as NB  # noqa: E402

USAGE = "usage: python code/02_notebooks.py [--root DIR] [SLUG ...]"


def build_one(root: Path, book, slug: str) -> Path:
    text, unknown = CH.fill(CH.source(root, slug).read_text(), CH.tokens(book, slug))
    if unknown:
        raise NB.BuildError(f"unknown token(s): {', '.join(sorted(set(unknown)))} "
                            f"(tokens: {', '.join(CH.tokens(book, slug))})")
    nb = NB.build(text, CH.label(slug), slug)
    # Stage 03 refuses a built notebook whose record no longer matches.
    nb.metadata["book"]["built_from"] = F.built_from(root, book, slug)
    out = CH.built(root, slug)
    out.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(nb, out)
    return out


def main(argv: list[str]) -> int:
    root, slugs = CH.cli(argv, USAGE)
    book = CH.load(root)
    slugs = slugs or book.slugs()
    unknown = [s for s in slugs if s not in book.slugs()]
    if unknown:
        print(f"02_notebooks: not in the table of contents of book.yml: {', '.join(unknown)}",
              file=sys.stderr)
        return 1
    failed = 0
    for slug in slugs:
        try:
            out = build_one(root, book, slug)
        except NB.BuildError as exc:
            print(f"{slug}: BUILD FAILED, {exc}", file=sys.stderr)
            failed += 1
            continue
        nb = nbformat.read(out, as_version=4)
        code = sum(c.cell_type == "code" for c in nb.cells)
        print(f"{slug}: built {out.relative_to(root)}, {len(nb.cells)} cells ({code} code)")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
