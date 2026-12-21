"""Stage 03: execute each built notebook in the Colab-pinned kernel and save it.

    python code/03_execute.py [--root DIR] [--fresh] [SLUG ...]

Reads data/derived/notebooks/<slug>.ipynb (stage 02), runs it top to bottom on
the `book-colab` kernel of .venv-nb/ (code/tools/nbenv.py), and writes
notebooks/<slug>.ipynb with its outputs and a freshness record
(code/freshness.py). The working directory is the book folder, so a chapter
reads data/<nn>/ from disk here and the same files from GitHub in Colab.

After execution the outputs of `widget` cells are cleared, widget state and
cell timings are dropped, and Plotly's MathJax 2 is removed (code/notebook.py).

ONLY PROSE CHANGED, SO THE OUTPUTS ARE KEPT. The outputs of a code cell depend
on its code and options, the data, the notebook lock, the pipeline code and the
token values, and never on the markdown around it. When all of those match the
committed notebook, its outputs are copied into the rebuilt notebook instead of
executing it again, which would only rewrite the chart bytes (Plotly draws
random identifiers). The notebook then differs from the committed one in its
markdown cells and the source hash of its record alone, which is what lets the
risk gate treat a prose-only edit as low risk (issue #13). The record names the
source the outputs were executed from, `executed_from`, so a reader can see
that they were kept. No kernel is needed for that path. `--fresh` executes
every chapter anyway, and `code/run_all.py --force` passes it.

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

USAGE = "usage: python code/03_execute.py [--root DIR] [--fresh] [SLUG ...]"
TIMEOUT = 600          # seconds for one cell
RENDERER = "colab"     # Plotly HTML that shows in Colab and on the website


def reuse(root: Path, book, slug: str, nb) -> bool:
    """Copy the outputs of the committed notebook into `nb` when only prose changed."""
    path = CH.notebook(root, slug)
    if not path.exists():
        return False
    try:
        old = nbformat.read(path, as_version=4)
    except Exception:           # a broken notebook is executed again, never reused
        return False
    record = old.metadata.get("book", {}).get("freshness")
    if not record:
        return False
    now = F.record(root, book, slug)
    if {k: v for k, v in record.items() if k != "source"} != {k: v for k, v in now.items() if k != "source"}:
        return False
    before = [c for c in old.cells if c.cell_type == "code"]
    after = [c for c in nb.cells if c.cell_type == "code"]
    if [NB.cell_key(c) for c in before] != [NB.cell_key(c) for c in after]:
        return False
    if any(c.execution_count is None or any(o.get("output_type") == "error" for o in c.outputs)
           for c in before):
        return False
    for was, cell in zip(before, after):
        cell.outputs, cell.execution_count = was.outputs, was.execution_count
    if "language_info" in old.metadata:
        nb.metadata["language_info"] = old.metadata["language_info"]
    nb.metadata["book"]["executed_from"] = old.metadata["book"].get("executed_from", record["source"])
    return True


def save(root: Path, book, slug: str, nb) -> Path:
    NB.finish(nb)
    nb.metadata["book"]["freshness"] = F.record(root, book, slug)
    nb.metadata["book"].setdefault("executed_from", nb.metadata["book"]["freshness"]["source"])
    nb.metadata["book"].pop("built_from", None)
    out = CH.notebook(root, slug)
    out.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(nb, out)
    return out


def execute_one(root: Path, book, slug: str, fresh: bool = False, kernel: list[str] | None = None) -> bool:
    """Write notebooks/<slug>.ipynb; `kernel` lists why the kernel is not ready, if it is not."""
    built = CH.built(root, slug)
    if not built.exists():
        print(f"{slug}: no built notebook; run 02_notebooks.py first", file=sys.stderr)
        return False
    nb = nbformat.read(built, as_version=4)
    if nb.metadata.get("book", {}).get("built_from") != F.built_from(root, book, slug):
        print(f"{slug}: the built notebook is older than its source or book.yml; "
              "run 02_notebooks.py first", file=sys.stderr)
        return False
    if not fresh and reuse(root, book, slug, nb):
        out = save(root, book, slug, nb)
        print(f"{slug}: only prose changed; kept the saved outputs and wrote {out.relative_to(root)}")
        return True
    if kernel:
        print(f"{slug}: cannot execute, the notebook environment is not ready ("
              + "; ".join(kernel) + "). Run: .venv/bin/python code/tools/nbenv.py build",
              file=sys.stderr)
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
    cleared = sum("widget" in c.metadata.get("tags", []) for c in nb.cells if c.cell_type == "code")
    out = save(root, book, slug, nb)
    print(f"{slug}: executed in {time.monotonic() - start:.0f} s, wrote {out.relative_to(root)} "
          f"({out.stat().st_size / 1e6:.1f} MB, {cleared} widget output(s) cleared)")
    return True


def kernel_problems() -> list[str]:
    if not (nbenv.ROOT / nbenv.VENV / "bin" / "python").exists():
        return ["it is not built"]
    problems, _ = nbenv.check_venv(nbenv.ROOT)
    return problems


def main(argv: list[str]) -> int:
    fresh = "--fresh" in argv
    root, slugs = CH.cli([a for a in argv if a != "--fresh"], USAGE)
    book = CH.load(root)
    slugs = slugs or book.slugs()
    kernel = kernel_problems()
    if not kernel:
        os.environ["JUPYTER_PATH"] = nbenv.kernel_env(nbenv.ROOT)["JUPYTER_PATH"]
        os.environ["PLOTLY_RENDERER"] = RENDERER
    ok = [execute_one(root, book, slug, fresh, kernel) for slug in slugs]
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
