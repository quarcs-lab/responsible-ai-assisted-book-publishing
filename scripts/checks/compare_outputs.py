"""Compare the code-emitted outputs with the committed ones, with a tolerance.

Linux is the reference environment (issue #11): the committed tables/,
figures/ and data/clean/ are what the `reproduce` job produces there, byte for
byte. Another machine, such as a Mac, uses other numerical libraries, so its
rebuild can differ in the last digits of a float and still be the same result.
This check says whether it is.

    python scripts/checks/compare_outputs.py            # rebuild HEAD in a copy, then compare
    python scripts/checks/compare_outputs.py --tree .   # compare a tree already rebuilt

The default mode never touches the working tree. It exports HEAD with
`git archive` into data/derived/_compare/ (git-ignored; real files, never
symlinks, because config.ROOT resolves its own location), runs
code/run_all.py there with this interpreter, compares that copy with the
committed files, and asserts that the committed files did not change.

The rules, per kind of file:
  text (tables/*.tex, *.md)   identical.
  data/clean/*.csv            same header and rows; a cell that is not a number
                              has the same text; numbers agree within rtol 1e-9
                              (atol 1e-12).
  data/clean/*.parquet        same columns and types; numbers within the same
                              tolerance, everything else equal.
  figures/*.pdf               the same objects, where a number in a drawing may
                              move by 0.01 point and an embedded font program
                              may differ, because it comes from the font
                              library and not from the data.

Exit 0 when every output is within tolerance, 1 when one is not, 2 on misuse.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import math
import re
import shutil
import subprocess
import sys
import tarfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUTS = ("tables", "figures", "data/clean")
RTOL, ATOL = 1e-9, 1e-12
PDF_ATOL = 0.01                         # PDF user units: 1/72 inch
SCRATCH = Path("data") / "derived" / "_compare"


def close(a: float, b: float) -> bool:
    if math.isnan(a) and math.isnan(b):
        return True
    return math.isclose(a, b, rel_tol=RTOL, abs_tol=ATOL)


def as_number(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None


def compare_csv(old: bytes, new: bytes) -> tuple[bool, str]:
    a = list(csv.reader(io.StringIO(old.decode("utf-8"))))
    b = list(csv.reader(io.StringIO(new.decode("utf-8"))))
    if len(a) != len(b):
        return False, f"{len(a)} rows committed, {len(b)} rebuilt"
    if a and a[0] != b[0]:
        return False, "the header differs"
    worst, moved = 0.0, 0
    for r, (row_a, row_b) in enumerate(zip(a, b)):
        if len(row_a) != len(row_b):
            return False, f"row {r + 1} has {len(row_a)} cells committed, {len(row_b)} rebuilt"
        for x, y in zip(row_a, row_b):
            if x == y:
                continue
            fx, fy = as_number(x), as_number(y)
            if fx is None or fy is None:
                return False, f"row {r + 1}: text {x!r} became {y!r}"
            if not close(fx, fy):
                return False, f"row {r + 1}: {x} became {y}, beyond the tolerance"
            moved += 1
            worst = max(worst, abs(fx - fy) / max(abs(fx), abs(fy), ATOL))
    return True, f"{moved} numbers moved, largest relative change {worst:.1e}" if moved else "same values"


def compare_parquet(old: bytes, new: bytes) -> tuple[bool, str]:
    import numpy as np
    import pandas as pd
    a, b = pd.read_parquet(io.BytesIO(old)), pd.read_parquet(io.BytesIO(new))
    if list(a.columns) != list(b.columns) or list(a.dtypes) != list(b.dtypes) or len(a) != len(b):
        return False, "columns, types or row count differ"
    worst = 0.0
    for col in a.columns:
        x, y = a[col], b[col]
        if pd.api.types.is_float_dtype(x):
            xs, ys = x.to_numpy(dtype=float), y.to_numpy(dtype=float)
            if not np.allclose(xs, ys, rtol=RTOL, atol=ATOL, equal_nan=True):
                return False, f"column {col} moves beyond the tolerance"
            with np.errstate(invalid="ignore", divide="ignore"):
                rel = np.abs(xs - ys) / np.maximum(np.maximum(np.abs(xs), np.abs(ys)), ATOL)
            worst = max(worst, float(np.nanmax(rel)) if len(rel) else 0.0)
        elif not x.equals(y):
            return False, f"column {col} differs"
    return True, f"largest relative change {worst:.1e}"


def pdf_objects(data: bytes) -> dict[int, tuple[bytes, bytes, bool]]:
    """Object number -> (dictionary, decompressed stream, is a font program)."""
    found = {}
    for m in re.finditer(rb"(\d+) 0 obj\s*(.*?)endobj", data, re.S):
        body = m.group(2)
        s = re.search(rb"stream\r?\n(.*?)\r?\nendstream", body, re.S)
        head, stream = (body[:s.start()], s.group(1)) if s else (body, b"")
        if s and b"/FlateDecode" in head:
            try:
                stream = zlib.decompress(stream)
            except zlib.error:
                pass
        font = bool(re.search(rb"/Length[123]\b|/Subtype\s*/(Type1C|CIDFontType0C|OpenType)", head))
        # Lengths follow the stream, and a font subset tag follows the subset.
        head = re.sub(rb"/Length\d?\s+\d+", b"/Length", head)
        head = re.sub(rb"/[A-Z]{6}\+", b"/SUBSET+", head)
        found[int(m.group(1))] = (head, stream, font)
    return found


def same_drawing(a: bytes, b: bytes) -> bool:
    """Equal token by token, where numbers may move by PDF_ATOL."""
    ta, tb = a.split(), b.split()
    if len(ta) != len(tb):
        return False
    for x, y in zip(ta, tb):
        if x == y:
            continue
        try:
            if abs(float(x) - float(y)) > PDF_ATOL:
                return False
        except ValueError:
            return False
    return True


def compare_pdf(old: bytes, new: bytes) -> tuple[bool, str]:
    a, b = pdf_objects(old), pdf_objects(new)
    if set(a) != set(b):
        return False, f"{len(a)} objects committed, {len(b)} rebuilt"
    fonts = 0
    for k in a:
        (ha, sa, fa), (hb, sb, fb) = a[k], b[k]
        if fa != fb:
            return False, f"object {k} is a font program in only one of them"
        if fa:
            fonts += sa != sb                   # the font program itself may differ
            continue
        if not same_drawing(ha, hb) or not same_drawing(sa, sb):
            return False, f"object {k} differs beyond {PDF_ATOL} point"
    return True, "the same drawing" + (", font subsets aside" if fonts else "")


def compare_file(path: str, old: bytes, new: bytes) -> tuple[bool, str]:
    if old == new:
        return True, "identical"
    if path.endswith(".csv"):
        return compare_csv(old, new)
    if path.endswith(".parquet"):
        return compare_parquet(old, new)
    if path.endswith(".pdf"):
        return compare_pdf(old, new)
    return False, "differs (text must be identical)"


def git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True).stdout


def committed_outputs(repo: Path) -> list[str]:
    return git(repo, "ls-files", "-z", "--", *OUTPUTS).decode().split("\0")[:-1]


def compare_tree(repo: Path, tree: Path) -> int:
    """Compare the outputs in `tree` with the files committed at HEAD in `repo`."""
    failed = 0
    paths = committed_outputs(repo)
    for path in paths:
        target = tree / path
        if not target.exists():
            ok, why = False, "missing from the rebuild"
        else:
            ok, why = compare_file(path, git(repo, "show", f"HEAD:{path}"), target.read_bytes())
        failed += not ok
        print(f"  {'ok  ' if ok else 'FAIL'}  {path}: {why}")
    extra = sorted(str(p.relative_to(tree)) for d in OUTPUTS if (tree / d).is_dir()
                   for p in (tree / d).rglob("*") if p.is_file()
                   and str(p.relative_to(tree)) not in paths and "__pycache__" not in p.parts)
    for path in extra:
        print(f"  FAIL  {path}: rebuilt but not committed")
    failed += len(extra)
    print(f"compare_outputs: {len(paths)} committed outputs, {failed} outside the tolerance.")
    return 1 if failed else 0


def fingerprint(repo: Path) -> str:
    h = hashlib.sha256()
    for path in committed_outputs(repo):
        h.update(path.encode() + b"\0" + (repo / path).read_bytes())
    return h.hexdigest()


def stage_store_files(repo: Path, scratch: Path) -> list[str]:
    """Copy every file data/STORE.lock lists into the scratch tree; return the ones missing.

    `git archive` carries only tracked files, and a data-store file is always
    git-ignored, so a pipeline input kept in the store would be absent from
    the copy. Each file is copied from the working tree only when its SHA-256
    is the one the lock records, so the rebuild reads exactly what CI pulls.
    """
    import json  # noqa: PLC0415
    lock_path = repo / "data" / "STORE.lock"
    if not lock_path.exists():
        return []
    missing = []
    for rel, entry in json.loads(lock_path.read_text()).get("files", {}).items():
        src = repo / rel
        if not src.is_file() or hashlib.sha256(src.read_bytes()).hexdigest() != entry["sha256"]:
            missing.append(rel)
            continue
        dst = scratch / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    return missing


def rebuild_and_compare(repo: Path) -> int:
    scratch = repo / SCRATCH
    before = fingerprint(repo)
    shutil.rmtree(scratch, ignore_errors=True)
    scratch.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(git(repo, "archive", "--format=tar", "HEAD"))) as tar:
        tar.extractall(scratch, filter="data")
    missing = stage_store_files(repo, scratch)
    if missing:
        print("compare_outputs: these data-store files are absent or differ from data/STORE.lock; "
              "run `code/tools/datastore.py pull` first:\n  " + "\n  ".join(missing))
        return 1
    print(f"compare_outputs: rebuilding HEAD in {SCRATCH}/ with {sys.executable}")
    run = subprocess.run([sys.executable, "code/run_all.py", "--strict", "--force"], cwd=scratch,
                         capture_output=True, text=True)
    if run.returncode != 0:
        print(run.stdout[-2000:], run.stderr[-2000:], sep="\n")
        print("compare_outputs: the rebuild failed, so nothing was compared.")
        return 1
    rc = compare_tree(repo, scratch)
    assert fingerprint(repo) == before, "the committed outputs changed during the check"
    return rc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--tree", type=Path, help="compare outputs already rebuilt in this tree")
    args = parser.parse_args(argv)
    if args.tree:
        tree = args.tree.resolve()
        return compare_tree(Path(git(tree, "rev-parse", "--show-toplevel").decode().strip()), tree)
    return rebuild_and_compare(ROOT)


if __name__ == "__main__":
    sys.exit(main())
