"""Stage 03: execute each built notebook in the Colab-pinned kernel and save it.

    python code/03_execute.py [--root DIR] [SLUG ...]

Reads data/derived/notebooks/<slug>.ipynb (stage 02), runs it top to bottom on
the `book-colab` kernel of .venv-nb/ (code/tools/nbenv.py), and writes
notebooks/<slug>.ipynb with its outputs and a freshness record
(code/freshness.py). The working directory is the book folder, so a chapter
reads data/<nn>/ from disk here and the same files from GitHub in Colab.

After execution the outputs of `widget` cells are cleared, widget state and
cell timings are dropped, and Plotly's MathJax 2 is removed (code/notebook.py).

It refuses a built notebook that is older than its source or its tokens: the
record would otherwise vouch for cells that are not the ones executed. A cell
that fails stops that chapter; the partly executed notebook is saved beside
the built one as <slug>.failed.ipynb, and the committed notebook is left alone.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tools"))
import chapters as CH  # noqa: E402
import freshness as F  # noqa: E402
import nbenv  # noqa: E402
import nbformat  # noqa: E402
import notebook as NB  # noqa: E402
from nbclient import NotebookClient  # noqa: E402
from nbclient.exceptions import CellExecutionError  # noqa: E402

USAGE = "usage: python code/03_execute.py [--root DIR] [SLUG ...]"
TIMEOUT = 600          # seconds for one cell
RENDERER = "colab"     # Plotly HTML that shows in Colab and on the website


def execute_one(root: Path, book, slug: str) -> bool:
    built = CH.built(root, slug)
    if not built.exists():
        print(f"{slug}: no built notebook; run 02_notebooks.py first", file=sys.stderr)
        return False
    nb = nbformat.read(built, as_version=4)
    if nb.metadata.get("book", {}).get("built_from") != F.built_from(root, book, slug):
        print(f"{slug}: the built notebook is older than its source or book.yml; "
              "run 02_notebooks.py first", file=sys.stderr)
        return False
    client = NotebookClient(nb, timeout=TIMEOUT, kernel_name=nbenv.KERNEL, record_timing=False,
                            resources={"metadata": {"path": str(root)}})
    # Widget outputs are cleared below anyway, and tracking them can make
    # nbclient wait for the full timeout on a cell that shows a large figure.
    client.comm_open_handlers = {}
    start = time.monotonic()
    try:
        client.execute()
    except CellExecutionError as exc:
        failed = built.with_suffix(".failed.ipynb")
        nbformat.write(nb, failed)
        print(f"{slug}: EXECUTION FAILED; the partial notebook is {failed.relative_to(root)}\n"
              f"{str(exc)[:3000]}", file=sys.stderr)
        return False
    cleared = NB.finish(nb)
    nb.metadata.setdefault("book", {})["freshness"] = F.record(root, book, slug)
    nb.metadata["book"].pop("built_from", None)
    out = CH.notebook(root, slug)
    out.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(nb, out)
    print(f"{slug}: executed in {time.monotonic() - start:.0f} s, wrote {out.relative_to(root)} "
          f"({out.stat().st_size / 1e6:.1f} MB, {cleared} widget output(s) cleared)")
    return True


def main(argv: list[str]) -> int:
    root, slugs = CH.cli(argv, USAGE)
    book = CH.load(root)
    slugs = slugs or book.slugs()
    problems, _ = nbenv.check_venv(nbenv.ROOT)
    if not (nbenv.ROOT / nbenv.VENV / "bin" / "python").exists():
        problems = ["it is not built"]
    if problems:
        print("03_execute: the notebook environment is not ready ("
              + "; ".join(problems) + "). Run: .venv/bin/python code/tools/nbenv.py build",
              file=sys.stderr)
        return 1
    os.environ["JUPYTER_PATH"] = nbenv.kernel_env(nbenv.ROOT)["JUPYTER_PATH"]
    os.environ["PLOTLY_RENDERER"] = RENDERER
    ok = [execute_one(root, book, slug) for slug in slugs]
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
