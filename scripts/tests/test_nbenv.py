"""The Colab-pinned notebook environment, code/tools/nbenv.py (issue #7).

The parsing and the consistency check run on text and temporary folders, so
no test needs the network. The committed env files are held to the check. The
last test executes a notebook on the built kernel, and skips where .venv-nb/
is not built (CI never builds it: no evidence rests on executing notebooks
there, only on the freshness of what an author executed).
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("nbenv_under_test", REPO / "code" / "tools" / "nbenv.py")
N = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = N
spec.loader.exec_module(N)

SHA = "443fd747d3cf91d15e22d26cb9f4128a1c0da4d2"
FREEZE = """\
absl-py==2.0.0
google-colab @ file:///colabtools/dist/google_colab-1.0.0.tar.gz
ipykernel==6.17.1
jupyter_client==7.4.9
numpy==2.4.6
Pandas==2.2.3
torch==2.9.0+cu126
# a comment
"""


def test_freeze_keeps_plain_pins_only():
    got = N.parse_freeze(FREEZE)
    assert set(got) == {"absl-py", "ipykernel", "jupyter-client", "numpy", "pandas"}
    assert got["pandas"] == ("Pandas", "2.2.3")
    assert got["jupyter-client"] == ("jupyter_client", "7.4.9")


def test_python_version_is_read_from_os_info():
    assert N.parse_python("# header\nUbuntu 24.04.5 LTS\nPython 3.13.18\nR version 4\n") == "3.13.18"
    with pytest.raises(ValueError):
        N.parse_python("Ubuntu only\n")


def test_rewrite_sets_colab_versions_and_keeps_comments():
    text = "# keep me\nnumpy==0\npandas==1.0  # trailing\n\nipykernel==6.17.1\n"
    new, changes, missing = N.rewrite_pins(text, N.parse_freeze(FREEZE))
    assert new == "# keep me\nnumpy==2.4.6\npandas==2.2.3  # trailing\n\nipykernel==6.17.1\n"
    assert changes == ["numpy 0 -> 2.4.6", "pandas 1.0 -> 2.2.3"] and missing == []


def test_rewrite_names_a_package_colab_lacks():
    _, _, missing = N.rewrite_pins("numpy==0\nnot-in-colab==0\n", N.parse_freeze(FREEZE))
    assert missing == ["not-in-colab"]


def test_a_universal_lock_may_list_a_package_twice():
    lock = "numpy==2.4.6 ; python_version >= '3.13' \\\n    --hash=sha256:aa\nnumpy==2.1.0 ; x \\\n"
    assert N.read_lock(lock) == {"numpy": {"2.4.6", "2.1.0"}}


# ------------------------------------------------- the consistency check ---
def tree(tmp_path: Path, **override) -> Path:
    """A consistent set of the four files; an override replaces one."""
    files = {
        "env/colab.json": json.dumps({"source": N.SOURCE_URL, "commit": SHA, "date": "2026-12-17",
                                      "python": "3.13.18",
                                      "packages": {"numpy": "2.4.6", "pandas": "2.2.3"}}),
        "env/colab-constraints.txt": N.constraints_text(N.parse_freeze(FREEZE), SHA, "2026-12-17"),
        "requirements-notebook.in": "# names\nnumpy==2.4.6\npandas==2.2.3\n",
        "requirements-notebook.txt": (
            "#    uv pip compile requirements-notebook.in --constraint env/colab-constraints.txt "
            "--universal --generate-hashes --python-version 3.13 --output-file requirements-notebook.txt\n"
            "numpy==2.4.6 \\\n    --hash=sha256:aa\npandas==2.2.3 \\\n    --hash=sha256:bb\n"),
    }
    files.update({k.replace("__", "/").replace("_dot_", "."): v for k, v in override.items()})
    for rel, text in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text)
    return tmp_path


def test_a_consistent_tree_has_no_problem(tmp_path):
    assert N.check_files(tree(tmp_path)) == []


@pytest.mark.parametrize("override, needle", [
    ({"requirements-notebook_dot_in": "numpy==2.4.5\npandas==2.2.3\n"}, "Colab ships 2.4.6"),
    ({"requirements-notebook_dot_in": "numpy==2.4.6\npandas==2.2.3\nplotly==5.24.1\n"},
     "list different packages"),
    ({"requirements-notebook_dot_in": "numpy==2.4.6\npandas==2.2.3\nplotly==5.24.1\n"},
     "plotly is not in the Colab runtime"),
    ({"requirements-notebook_dot_txt": "#  --constraint env/colab-constraints.txt --python-version 3.13\n"
                                       "numpy==2.4.6\npandas==2.1.0\n"}, "pandas is locked at 2.1.0"),
    ({"requirements-notebook_dot_txt": "#  --constraint env/colab-constraints.txt --python-version 3.12\n"
                                       "numpy==2.4.6\npandas==2.2.3\n"}, "not compiled for Python 3.13"),
    ({"requirements-notebook_dot_txt": "#  --python-version 3.13\nnumpy==2.4.6\npandas==2.2.3\n"},
     "not compiled against"),
    ({"env__colab-constraints_dot_txt": N.constraints_text(N.parse_freeze(FREEZE), "f" * 40, "2026-12-01")},
     "was not written from commit"),
])
def test_each_disagreement_is_named(tmp_path, override, needle):
    problems = N.check_files(tree(tmp_path, **override))
    assert any(needle in p for p in problems), problems


def test_a_recorded_version_that_disagrees_with_the_pin_is_named(tmp_path):
    root = tree(tmp_path)
    data = json.loads((root / "env/colab.json").read_text())
    data["packages"]["numpy"] = "2.0.0"
    (root / "env/colab.json").write_text(json.dumps(data))
    assert any("numpy is 2.0.0" in p for p in N.check_files(root))


def test_an_unbuilt_environment_is_a_note_not_a_problem(tmp_path):
    problems, notes = N.check_venv(tree(tmp_path))
    assert problems == [] and "not built" in notes[0]


def test_kernel_env_puts_the_venv_kernels_first(tmp_path):
    env = N.kernel_env(tmp_path, base={"JUPYTER_PATH": "/elsewhere"})
    assert env["JUPYTER_PATH"] == f"{tmp_path}/.venv-nb/share/jupyter:/elsewhere"
    assert N.kernel_env(tmp_path, base={})["JUPYTER_PATH"] == f"{tmp_path}/.venv-nb/share/jupyter"


def test_compare_names_each_difference():
    colab = {"python": "3.13.18", "packages": {"numpy": "2.4.6", "pandas": "2.2.3"}}
    live = {"python": "3.13.19", "packages": {"numpy": "2.4.6", "Pandas": "2.3.0"}}
    assert N.compare(colab, live) == ["Python: recorded 3.13.18, Colab runs 3.13.19",
                                      "pandas: recorded 2.2.3, Colab runs 2.3.0"]
    assert N.compare(colab, {"python": "3.13.18", "packages": colab["packages"]}) == []


def test_the_probe_cell_names_every_pinned_package(tmp_path):
    cell = N.probe_cell(tree(tmp_path))
    assert "['numpy', 'pandas']" in cell and "platform.python_version()" in cell


def test_build_dry_run_changes_nothing(tmp_path, capsys):
    root = tree(tmp_path)
    assert N.cmd_build(root, force=False, dry_run=True) == 0
    out = capsys.readouterr().out
    assert "uv venv .venv-nb --python 3.13" in out and "--prefix .venv-nb" in out
    assert not (root / ".venv-nb").exists()


# ------------------------------------------------------- the real files ---
def test_the_committed_env_files_agree():
    assert N.check_files(REPO) == []


def test_every_notebook_package_carries_its_colab_version():
    colab = json.loads((REPO / "env" / "colab.json").read_text())
    pins = N.read_pins((REPO / "requirements-notebook.in").read_text())
    assert {name: v for name, v in pins.values()} == colab["packages"]


@pytest.mark.skipif(not (REPO / ".venv-nb" / "bin" / "python").exists(),
                    reason=".venv-nb/ is not built here (CI never builds it)")
def test_a_notebook_executes_on_the_built_kernel(monkeypatch):
    import nbformat
    from nbclient import NotebookClient

    problems, _ = N.check_venv(REPO)
    assert problems == [], problems
    # nbclient finds kernels through the process environment.
    monkeypatch.setenv("JUPYTER_PATH", N.kernel_env(REPO)["JUPYTER_PATH"])
    nb = nbformat.v4.new_notebook()
    nb.cells = [nbformat.v4.new_code_cell(
        "import importlib.metadata as m, platform, numpy, pandas, ipywidgets\n"
        "print(platform.python_version()[:4], numpy.__version__, pandas.__version__, "
        "m.version('plotly'), ipywidgets.__version__)")]
    NotebookClient(nb, kernel_name=N.KERNEL, timeout=120,
                   resources={"metadata": {"path": str(REPO)}}).execute()
    printed = nb.cells[0].outputs[0]["text"].split()
    colab = json.loads((REPO / "env" / "colab.json").read_text())
    pins = colab["packages"]
    assert printed == [colab["python"][:4], pins["numpy"], pins["pandas"], pins["plotly"],
                       pins["ipywidgets"]]
