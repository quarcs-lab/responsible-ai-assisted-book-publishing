"""The tolerance check for outputs rebuilt off the reference system (issue #11).

A Mac rebuild differs from the Linux reference in the last digits of a float,
and a figure can differ in its embedded font subset. Those must pass. A changed
estimate, a changed word, a moved line in a figure, or a missing file must not.
"""
from __future__ import annotations

import importlib.util
import subprocess
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("compare_outputs", ROOT / "scripts/checks/compare_outputs.py")
CO = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CO)

CSV = b"term,estimate,n,note\nk,1.0170149843235095,378,own\nconst,8.070628546810592,378,\n"


def pdf(drawing: bytes, font: bytes = b"FONTDATA", tag: bytes = b"ABCDEF") -> bytes:
    """A minimal matplotlib-like PDF: a drawing stream and a font program."""
    def obj(n: int, head: bytes, stream: bytes) -> bytes:
        z = zlib.compress(stream)
        return (b"%d 0 obj\n<< " % n + head + b" /Length %d /Filter /FlateDecode >>\n" % len(z)
                + b"stream\n" + z + b"\nendstream\nendobj\n")
    return (b"%PDF-1.4\n" + obj(1, b"", drawing)
            + obj(2, b"/Length1 %d" % len(font), font)
            + b"3 0 obj\n<< /Type /Font /BaseFont /" + tag + b"+DejaVuSans >>\nendobj\n"
            + b"xref\n0 4\ntrailer\n<< /Size 4 >>\nstartxref\n%d\n%%%%EOF\n" % (100 + len(font)))


def test_identical_bytes_pass():
    assert CO.compare_file("tables/tab2_levels.tex", b"x & 1.625", b"x & 1.625")[0]


def test_text_must_be_identical():
    assert not CO.compare_file("tables/tab2_levels.tex", b"x & 1.625", b"x & 1.626")[0]


def test_csv_last_digits_pass_and_are_counted():
    rebuilt = CSV.replace(b"1.0170149843235095", b"1.0170149843235101")
    ok, why = CO.compare_file("data/clean/estimates.csv", CSV, rebuilt)
    assert ok and "1 numbers moved" in why


@pytest.mark.parametrize("old,new", [
    (b"1.0170149843235095", b"1.0170150"),       # an estimate that really moved
    (b"own", b"own_early"),                        # a text cell
    (b"378,own", b"379,own"),                      # a count
])
def test_csv_real_changes_fail(old, new):
    assert not CO.compare_file("data/clean/estimates.csv", CSV, CSV.replace(old, new, 1))[0]


def test_csv_row_count_and_header_fail():
    assert not CO.compare_file("data/clean/x.csv", CSV, CSV + b"z,1,1,\n")[0]
    assert not CO.compare_file("data/clean/x.csv", CSV, CSV.replace(b"term", b"name", 1))[0]


def test_parquet_tolerance(tmp_path):
    pd = pytest.importorskip("pandas")
    frame = pd.DataFrame({"country": ["A", "B"], "g": [0.04392181727798974, 0.1]})
    moved = frame.assign(g=[0.04392181727798992, 0.1])
    wrong = frame.assign(g=[0.0439, 0.1])
    paths = {}
    for name, f in {"base": frame, "moved": moved, "wrong": wrong}.items():
        paths[name] = tmp_path / f"{name}.parquet"
        f.to_parquet(paths[name], index=False)
    base = paths["base"].read_bytes()
    assert CO.compare_file("data/clean/panel.parquet", base, paths["moved"].read_bytes())[0]
    assert not CO.compare_file("data/clean/panel.parquet", base, paths["wrong"].read_bytes())[0]


def test_pdf_font_subset_and_tiny_moves_pass():
    drawing = b"q 72 72 m 144.125 200.5 l S Q"
    ok, why = CO.compare_file("figures/f.pdf", pdf(drawing), pdf(drawing, b"OTHER FONT SUBSET", b"GHIJKL"))
    assert ok and "font" in why
    ok, why = CO.compare_file("figures/f.pdf", pdf(drawing), pdf(b"q 72 72 m 144.128 200.5 l S Q"))
    assert ok and "font" not in why


@pytest.mark.parametrize("new", [b"q 72 72 m 150 200.5 l S Q", b"q 72 72 m 144.125 200.5 l f Q"])
def test_pdf_drawing_changes_fail(new):
    assert not CO.compare_file("figures/f.pdf", pdf(b"q 72 72 m 144.125 200.5 l S Q"), pdf(new))[0]


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.org",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


def test_tree_mode_reports_moved_missing_and_extra_files(tmp_path, capsys):
    (tmp_path / "tables").mkdir()
    (tmp_path / "data" / "clean").mkdir(parents=True)
    (tmp_path / "tables" / "t.tex").write_text("x & 1.625\n")
    (tmp_path / "data" / "clean" / "estimates.csv").write_bytes(CSV)
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "outputs")
    (tmp_path / "data" / "clean" / "estimates.csv").write_bytes(
        CSV.replace(b"1.0170149843235095", b"1.0170149843235101"))
    assert CO.main(["--tree", str(tmp_path)]) == 0
    (tmp_path / "tables" / "new.tex").write_text("extra\n")
    assert CO.main(["--tree", str(tmp_path)]) == 1
    assert "rebuilt but not committed" in capsys.readouterr().out
    (tmp_path / "tables" / "new.tex").unlink()
    (tmp_path / "tables" / "t.tex").unlink()
    assert CO.main(["--tree", str(tmp_path)]) == 1


def test_the_reproduce_gate_sees_a_changed_and_a_new_output(tmp_path):
    """Issue #48: the gate of the reproduce job, run as the workflow writes it.

    `git diff --exit-code` compares tracked files only, so it passed a run that
    wrote an output no commit holds, and the job never kept the artifact.
    """
    workflow = (ROOT / ".github" / "workflows" / "reproduce.yml").read_text()
    gates = [line.strip() for line in workflow.splitlines()
             if line.strip().startswith('test -z "$(git status --porcelain')]
    assert len(gates) == 2 and gates[0] == gates[1], "both comparison steps must gate the same way"
    assert "--exit-code" not in workflow, "a git diff gate is blind to an output no commit holds"

    def run(command: str) -> int:
        return subprocess.run(["bash", "-c", command], cwd=tmp_path, capture_output=True).returncode

    for rel in ("tables/t.tex", "figures/f.pdf", "data/clean/c.csv"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("committed\n")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "outputs")
    assert run(gates[0]) == 0, "a clean tree must pass"

    (tmp_path / "tables" / "t.tex").write_text("changed\n")
    assert run(gates[0]) != 0, "a changed output must fail"
    git(tmp_path, "checkout", "-q", "--", "tables/t.tex")

    (tmp_path / "figures" / "new.pdf").write_text("written, never committed\n")
    assert run(gates[0]) != 0, "a new output must fail"
    assert run("git diff --stat --exit-code -- tables figures data/clean") == 0, "the old gate passed it"


def test_the_rebuild_copy_carries_each_store_file_whose_digest_matches(tmp_path):
    """A `git archive` holds no ignored file, so the store files are copied in (issue #58)."""
    import hashlib  # noqa: PLC0415
    import json  # noqa: PLC0415
    repo, scratch = tmp_path / "repo", tmp_path / "scratch"
    body = b"a large input kept out of git\n"
    rel_ok, rel_gone, rel_changed = "data/raw/big/a.bin", "data/raw/big/b.bin", "data/raw/big/c.bin"
    for rel in (rel_ok, rel_changed):
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_bytes(body)
    (repo / rel_changed).write_bytes(body + b"edited after the push\n")
    digest = hashlib.sha256(body).hexdigest()
    lock = {"files": {rel: {"sha256": digest} for rel in (rel_ok, rel_gone, rel_changed)}}
    (repo / "data" / "STORE.lock").write_text(json.dumps(lock))
    missing = CO.stage_store_files(repo, scratch)
    assert sorted(missing) == sorted([rel_gone, rel_changed])
    assert (scratch / rel_ok).read_bytes() == body
    assert not (scratch / rel_gone).exists() and not (scratch / rel_changed).exists()


def test_an_empty_or_absent_store_needs_no_copy(tmp_path):
    assert CO.stage_store_files(tmp_path, tmp_path / "scratch") == []
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "STORE.lock").write_text('{"files": {}}')
    assert CO.stage_store_files(tmp_path, tmp_path / "scratch") == []
