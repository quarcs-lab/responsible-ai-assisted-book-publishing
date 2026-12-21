"""The stage cache of run_all.py (issue #12).

A toy two-stage pipeline in a temporary folder exercises every reason to rerun
and every reason to skip, so no test here can touch the committed outputs. The
last tests hold the real declarations in run_all.py to the stage code and to the
committed files, because a stage that reads an undeclared file is the one way a
cache like this can hand back a stale result.
"""
from __future__ import annotations

import ast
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


# --------------------------------------------------------------------------- #
# the real declarations in run_all.py
# --------------------------------------------------------------------------- #
DIRS = {"DERIVED", "TABLES", "FIGURES", "CLEAN"}


def is_raw(attr: str) -> bool:
    """config names every raw input RAW_<SOMETHING>, a file or a folder of files."""
    return attr.startswith("RAW_")


def config_value(node: ast.AST, module: Path):
    """C.NAME or a string literal, resolved without evaluating any code."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
            and node.value.id == "C"):
        return getattr(RA.C, node.attr)
    raise AssertionError(f"{module.name}: cannot resolve {ast.unparse(node)}; "
                         "build data paths as C.<DIR> / C.<NAME> or C.<DIR> / \"name\"")


def config_paths(module: Path) -> set[Path]:
    """Every path a module builds from config: C.RAW_<X>, or C.<DIR> / <name>."""
    found, joined = set(), set()
    tree = ast.parse(module.read_text())
    for node in ast.walk(tree):
        if (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)
                and isinstance(node.left, ast.Attribute)
                and (node.left.attr in DIRS or is_raw(node.left.attr))):
            found.add(config_value(node.left, module) / config_value(node.right, module))
            joined.add(id(node.left))
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and is_raw(node.attr) and id(node) not in joined:
            found.add(config_value(node, module))
    return found


@pytest.mark.parametrize("stage", RA.STAGES, ids=lambda s: s.name)
def test_every_path_a_stage_builds_from_config_is_declared(stage):
    declared = set(stage.inputs) | set(stage.outputs)
    used = set().union(*(config_paths(m) for m in CACHE.local_modules(stage.script)))
    assert used, f"{stage.name}: found no config path at all, so this test is blind"
    assert used <= declared, f"{stage.name} uses undeclared paths: {sorted(map(str, used - declared))}"


def test_every_committed_output_is_written_by_exactly_one_stage():
    committed = subprocess.run(["git", "-C", str(REPO), "ls-files", "--", "tables", "figures",
                                "data/clean"], capture_output=True, text=True, check=True)
    # The suite imports config in fixture mode, so map each committed folder
    # to the folder config points at, which is where the declarations point.
    folder = {"tables": RA.C.TABLES, "figures": RA.C.FIGURES, "data/clean": RA.C.CLEAN}
    files = set()
    for p in committed.stdout.split():
        if not p.endswith("README.md"):
            top = "data/clean" if p.startswith("data/clean/") else p.split("/")[0]
            files.add(folder[top] / p[len(top) + 1:])
    writers = [p for s in RA.STAGES for p in s.outputs]
    assert len(writers) == len(set(writers)), "two stages declare the same output"
    assert files <= set(writers), f"not declared: {sorted(map(str, files - set(writers)))}"
    shipped = {p for p in writers if any(d in p.parents for d in folder.values())}
    assert shipped, "no stage declares a committed output, so this test is blind"
    assert shipped <= files, f"declared but not committed: {sorted(map(str, shipped - files))}"


def test_ci_and_the_mac_check_always_rebuild_everything():
    workflow = (REPO / ".github" / "workflows" / "reproduce.yml").read_text()
    runs = [line for line in workflow.splitlines() if "code/run_all.py" in line]
    assert len(runs) == 2 and all("--force" in line for line in runs)
    assert '"--force"' in (REPO / "scripts" / "checks" / "compare_outputs.py").read_text()
