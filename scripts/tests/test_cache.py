"""The stage cache of run_all.py (issue #12).

A toy two-stage pipeline in a temporary folder exercises every reason to rerun
and every reason to skip, so no test here can touch the committed outputs. The
book stages declare their inputs and outputs from step 4 of issue #1 on, and
their tests
hold those declarations to the stage code.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("run_all_under_test", REPO / "code" / "run_all.py")
RA = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RA)
import cache as CACHE  # noqa: E402  (run_all put code/ on sys.path)
Cache, Stage = RA.Cache, RA.Stage

HELPER = "def words(text):\n    return sorted(set(text.split()))\n"
STAGE_A = """import pathlib, helper
text = pathlib.Path("in.txt").read_text()
if "FAIL" in text:
    raise SystemExit(1)
if "SILENT" not in text:
    pathlib.Path("mid.txt").write_text(" ".join(helper.words(text)))
with open("runs.log", "a") as fh:
    fh.write("a\\n")
"""
STAGE_B = """import pathlib
pathlib.Path("out.txt").write_text(pathlib.Path("mid.txt").read_text().upper())
with open("runs.log", "a") as fh:
    fh.write("b\\n")
"""


class Toy:
    def __init__(self, root: Path):
        self.root = root
        (root / "code").mkdir()
        (root / "code" / "helper.py").write_text(HELPER)
        (root / "code" / "stage_a.py").write_text(STAGE_A)
        (root / "code" / "stage_b.py").write_text(STAGE_B)
        (root / "in.txt").write_text("beta alpha")
        (root / ".python-version").write_text("3.14\n")
        (root / "requirements.txt").write_text("pandas==3.0.3\n")
        self.a = Stage(root / "code" / "stage_a.py", inputs=(root / "in.txt",),
                       outputs=(root / "mid.txt",))
        self.b = Stage(root / "code" / "stage_b.py", inputs=(root / "mid.txt",),
                       outputs=(root / "out.txt",))
        self.manifest = root / "derived" / "_cache" / "manifest.json"

    def run(self, force: bool = False, env: dict | None = None) -> list[str]:
        """Run the pipeline through run_all.run_cached; return the stages that ran."""
        log = self.root / "runs.log"
        log.write_text("")
        env = env or {"OPENBLAS_NUM_THREADS": "1", "HOME": "/irrelevant"}

        def execute(stage):
            r = subprocess.run([sys.executable, str(stage.script)], cwd=self.root)
            if r.returncode != 0:
                raise SystemExit(f"{stage.name} exited {r.returncode}")

        RA.run_cached([self.a, self.b], env, Cache(self.root, self.manifest), force, run=execute)
        return log.read_text().split()


@pytest.fixture
def toy(tmp_path):
    t = Toy(tmp_path)
    assert t.run() == ["a", "b"]
    return t


def test_unchanged_inputs_skip_every_stage(toy):
    assert toy.run() == []


def test_force_reruns_every_stage(toy):
    assert toy.run(force=True) == ["a", "b"]


def test_a_changed_input_reruns_the_stage_and_what_depends_on_it(toy):
    (toy.root / "in.txt").write_text("gamma beta alpha")
    assert toy.run() == ["a", "b"]


def test_identical_bytes_stop_the_ripple(toy):
    (toy.root / "in.txt").write_text("alpha beta alpha")     # the same words, so the same mid.txt
    assert toy.run() == ["a"]


@pytest.mark.parametrize("damage", ["delete", "edit"])
def test_a_deleted_or_edited_output_reruns_its_stage(toy, damage):
    out = toy.root / "out.txt"
    out.unlink() if damage == "delete" else out.write_text("HAND EDITED")
    assert toy.run() == ["b"]
    assert out.read_text() == "ALPHA BETA"


def test_an_edited_helper_module_reruns_the_stages_that_import_it(toy):
    (toy.root / "code" / "helper.py").write_text(HELPER + "# a comment\n")
    assert toy.run() == ["a"]


def test_an_edited_stage_script_reruns_it(toy):
    (toy.root / "code" / "stage_b.py").write_text(STAGE_B + "# a comment\n")
    assert toy.run() == ["b"]


@pytest.mark.parametrize("name", [".python-version", "requirements.txt"])
def test_a_changed_environment_reruns_everything(toy, name):
    (toy.root / name).write_text("changed\n")
    assert toy.run() == ["a", "b"]


def test_a_new_package_version_reruns_everything(toy, monkeypatch):
    real = CACHE.environment()
    monkeypatch.setattr(CACHE, "environment",
                        lambda: {**real, "packages": real["packages"] + ["numpy==99"]})
    assert toy.run() == ["a", "b"]


def test_a_changed_math_variable_reruns_everything(toy):
    assert toy.run(env={"OPENBLAS_NUM_THREADS": "4", "HOME": "/irrelevant"}) == ["a", "b"]


def test_other_environment_variables_do_not_count(toy):
    assert toy.run(env={"OPENBLAS_NUM_THREADS": "1", "HOME": "/elsewhere"}) == []


def test_a_failed_stage_leaves_no_record_and_runs_again(toy):
    (toy.root / "in.txt").write_text("FAIL")
    with pytest.raises(SystemExit):
        toy.run()
    (toy.root / "in.txt").write_text("beta alpha")     # back to the inputs of the last success
    assert toy.run() == ["a"]


def test_a_stage_that_does_not_write_its_declared_output_is_an_error(toy):
    (toy.root / "mid.txt").unlink()
    (toy.root / "in.txt").write_text("SILENT")
    with pytest.raises(SystemExit, match="did not write its declared output"):
        toy.run()


def test_a_missing_input_never_counts_as_up_to_date(toy):
    (toy.root / "in.txt").unlink()
    fresh, key, why = Cache(toy.root, toy.manifest).check(toy.a)
    assert (fresh, key) == (False, None) and "missing" in why


def test_a_directory_input_covers_every_file_under_it(tmp_path):
    t = Toy(tmp_path)
    data = tmp_path / "rawdir"
    (data / "sub").mkdir(parents=True)
    (data / "sub" / "one.csv").write_text("1\n")
    t.a = Stage(t.a.script, inputs=(t.root / "in.txt", data), outputs=t.a.outputs)
    assert t.run() == ["a", "b"]
    assert t.run() == []
    (data / "sub" / "two.csv").write_text("2\n")
    assert t.run() == ["a"]


def test_a_corrupt_manifest_means_a_cold_run(toy):
    toy.manifest.write_text("{not json")
    assert toy.run() == ["a", "b"]


def test_the_documented_blind_spot_same_size_and_mtime(toy):
    """The hash memo trusts (size, mtime_ns); --force is the answer to any doubt."""
    path = toy.root / "in.txt"
    before = path.stat()
    path.write_text("alpha gamm")                        # same length as "beta alpha"
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert toy.run() == []
    assert toy.run(force=True) == ["a", "b"]


def test_one_script_run_per_chapter_keeps_one_record_per_chapter(tmp_path):
    script = tmp_path / "code" / "per_chapter.py"
    script.parent.mkdir()
    script.write_text("pass\n")
    (tmp_path / "a.txt").write_text("a")
    (tmp_path / "b.txt").write_text("b")
    one = Stage(script, inputs=(tmp_path / "a.txt",), args=("ch01-one",))
    two = Stage(script, inputs=(tmp_path / "b.txt",), args=("ch02-two",))
    assert (one.name, two.name) == ("per_chapter.py ch01-one", "per_chapter.py ch02-two")
    cache = CACHE.Cache(tmp_path, tmp_path / "manifest.json")
    cache.record(one, cache.check(one)[1])
    assert cache.check(one)[0] and not cache.check(two)[0]
    (tmp_path / "b.txt").write_text("changed")
    assert cache.check(one)[0]
