"""The template upgrade tool and the manifest it reads (issue #15, D-0028).

The first tests build a small template repository with two tagged versions and
a project made from the first, with local changes, and hold the tool to its
promises: a shared file is replaced only when the project left it alone, a
changed one is reported and kept, a project file is never written, the core
block of a marked file is replaced while the project's part stays, and `check`
writes nothing. The last tests hold `.template/manifest.toml` to this tree.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("template_upgrade", REPO / "scripts" / "template" / "upgrade.py")
U = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = U          # dataclasses look their module up while it loads
spec.loader.exec_module(U)

MANIFEST_V1 = """version = "1.0.0"
template_only = ["tonly.md"]
core_marked = []
core = [".template/manifest.toml", "core/**"]
advise = ["adv.txt"]
"""
# v1 has no marked file yet; v2 marks the manual, as v3.0.0 marked CLAUDE.md.
MANIFEST_V2 = MANIFEST_V1.replace('"1.0.0"', '"2.0.0"').replace("core_marked = []",
                                                                 'core_marked = ["MANUAL.md"]')
MANUAL_V1 = "# Manual\n\nThe template's intro.\n\n## Shared rules\nrule one\n"
BLOCK_V2 = ("<!-- TEMPLATE-CORE:BEGIN. The template owns this block. -->\n"
            "## Shared rules\nrule one\nrule two\n<!-- TEMPLATE-CORE:END -->\n")
MANUAL_V2 = "# Manual\n\nThe template's intro.\n\n" + BLOCK_V2


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True).stdout


def new_repo(path: Path) -> Path:
    path.mkdir(parents=True)
    git(path, "init", "-q", "-b", "main")
    git(path, "config", "user.email", "t@example.invalid")
    git(path, "config", "user.name", "test")
    git(path, "config", "commit.gpgsign", "false")
    return path


def write(root: Path, files: dict[str, str | None], executable: set[str] = frozenset()) -> None:
    for rel, text in files.items():
        f = root / rel
        if text is None:
            f.unlink()
            continue
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
        f.chmod(0o755 if rel in executable else 0o644)


def commit(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


V1 = {".template/manifest.toml": MANIFEST_V1, "core/a.txt": "a1\n", "core/b.txt": "b1\n",
      "core/old.txt": "old1\n", "core/run.sh": "echo 1\n", "MANUAL.md": MANUAL_V1,
      "adv.txt": "adv1\n", "proj.txt": "the template's example\n", "tonly.md": "template only\n"}


@pytest.fixture
def world(tmp_path):
    """A template with tags v1.0.0 and v2.0.0, and a project made from v1.0.0
    that changed core/b.txt, its own intro, and its own file."""
    tpl = new_repo(tmp_path / "template")
    write(tpl, V1, executable={"core/run.sh"})
    commit(tpl, "v1")
    git(tpl, "tag", "v1.0.0")
    write(tpl, {".template/manifest.toml": MANIFEST_V2, "core/a.txt": "a2\n", "core/b.txt": "b2\n",
                "core/new.txt": "new2\n", "core/old.txt": None, "core/run.sh": "echo 2\n",
                "MANUAL.md": MANUAL_V2, "adv.txt": "adv2\n"}, executable={"core/run.sh"})
    commit(tpl, "v2")
    git(tpl, "tag", "v2.0.0")

    proj = new_repo(tmp_path / "project")
    write(proj, {k: v for k, v in V1.items() if k != "tonly.md"}, executable={"core/run.sh"})
    write(proj, {"core/b.txt": "b1, changed by the project\n",
                 "MANUAL.md": MANUAL_V1.replace("The template's intro.", "Our own study."),
                 "proj.txt": "our data\n"})
    commit(proj, "the project")
    git(proj, "switch", "-q", "-c", "template-upgrade")
    return tpl, proj


def run(capsys, *args: str) -> tuple[int, str, str]:
    code = U.main(list(args))
    out = capsys.readouterr()
    return code, out.out, out.err


def snapshot(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in sorted(root.rglob("*")) if p.is_file() and ".git" not in p.parts}


def section(text: str, title_start: str) -> list[str]:
    """The paths listed under the report heading that starts with title_start."""
    m = re.search(rf"^### {re.escape(title_start)}.*?\n\n(.*?)(?:\n### |\Z)", text, re.S | re.M)
    return re.findall(r"^- `([^`]+)`", m.group(1), re.M) if m else []


def test_check_reports_every_action_and_writes_nothing(world, capsys):
    tpl, proj = world
    before = snapshot(proj)
    code, out, _ = run(capsys, "check", "--project", str(proj), "--template", str(tpl))
    assert code == 1
    assert "v2.0.0" in out, "the default ref is the newest v* tag"
    assert section(out, "Added") == ["core/new.txt"]
    assert sorted(section(out, "Updated")) == [".template/manifest.toml", "core/a.txt", "core/run.sh"]
    assert section(out, "Conflicts") == ["core/b.txt"]
    assert section(out, "Core block adopted") == ["MANUAL.md"]
    assert section(out, "Removed") == ["core/old.txt"]
    assert section(out, "Project files where") == ["adv.txt"]
    assert "proj.txt" not in out and "tonly.md" not in out
    assert snapshot(proj) == before


def test_apply_writes_core_keeps_project_and_conflicts(world, capsys):
    tpl, proj = world
    code, out, _ = run(capsys, "apply", "--project", str(proj), "--template", str(tpl))
    assert code == 1, "a conflict is left, so the exit says so"
    assert (proj / "core/a.txt").read_text() == "a2\n"
    assert (proj / "core/new.txt").read_text() == "new2\n"
    assert (proj / "core/b.txt").read_text() == "b1, changed by the project\n"
    assert (proj / "proj.txt").read_text() == "our data\n"
    assert (proj / "adv.txt").read_text() == "adv1\n"
    assert not (proj / "core/old.txt").exists()
    assert not (proj / "tonly.md").exists()
    assert os.access(proj / "core/run.sh", os.X_OK)
    manual = (proj / "MANUAL.md").read_text()
    assert manual == "# Manual\n\nOur own study.\n\n" + BLOCK_V2
    installed = json.loads((proj / ".template/installed.json").read_text())
    assert installed["version"] == "2.0.0" and installed["ref"] == "v2.0.0"
    assert installed["commit"] == git(tpl, "rev-parse", "v2.0.0").strip()
    assert "(applied)" in out


def test_take_template_resolves_a_conflict(world, capsys):
    tpl, proj = world
    code, out, _ = run(capsys, "apply", "--project", str(proj), "--template", str(tpl),
                       "--take-template", "core/b.txt")
    assert code == 0
    assert (proj / "core/b.txt").read_text() == "b2\n"
    assert "local changes replaced, as asked" in out


def test_after_an_upgrade_check_is_clean(world, capsys):
    tpl, proj = world
    run(capsys, "apply", "--project", str(proj), "--template", str(tpl), "--take-template", "core/b.txt")
    commit(proj, "upgrade")
    code, out, _ = run(capsys, "check", "--project", str(proj), "--template", str(tpl))
    assert "Nothing to do" in out
    assert section(out, "Project files where") == ["adv.txt"], "advice stays until a person acts"
    assert code == 0


def test_a_marked_file_keeps_text_on_both_sides_of_the_block(world, capsys):
    tpl, proj = world
    old_block = BLOCK_V2.replace("rule two\n", "")
    write(proj, {"MANUAL.md": "# Ours\n\n" + old_block + "\nAn appendix of ours.\n"})
    write(tpl, {"MANUAL.md": "# Manual\n\n" + old_block})      # a version with markers in history
    commit(tpl, "v2.1 interim")
    write(tpl, {"MANUAL.md": MANUAL_V2})
    commit(tpl, "v2.1")
    git(tpl, "tag", "v2.1.0")
    commit(proj, "ours")
    code, out, _ = run(capsys, "apply", "--project", str(proj), "--template", str(tpl),
                       "--take-template", "core/b.txt")
    assert code == 0
    assert (proj / "MANUAL.md").read_text() == "# Ours\n\n" + BLOCK_V2 + "\nAn appendix of ours.\n"


def test_a_locally_changed_core_block_is_a_conflict(world, capsys):
    tpl, proj = world
    write(proj, {"MANUAL.md": "# Ours\n\n## Shared rules\nrule one, as we prefer it\n"})
    commit(proj, "ours")
    code, out, _ = run(capsys, "apply", "--project", str(proj), "--template", str(tpl))
    assert "MANUAL.md" in section(out, "Conflicts")
    assert (proj / "MANUAL.md").read_text() == "# Ours\n\n## Shared rules\nrule one, as we prefer it\n"


def test_diff_of_a_marked_file_shows_only_the_shared_block(world, capsys):
    tpl, proj = world
    write(proj, {"MANUAL.md": "# Ours\n\nOur long introduction.\n\n## Shared rules\nrule one, as we prefer it\n"})
    commit(proj, "ours")
    code, out, _ = run(capsys, "diff", "MANUAL.md", "--project", str(proj), "--template", str(tpl))
    assert code == 0
    assert "(shared block)" in out
    assert "-rule one, as we prefer it" in out and "+rule two" in out
    assert "introduction" not in out and "intro." not in out and "TEMPLATE-CORE" not in out


def test_a_marked_file_without_its_anchor_is_a_conflict(world, capsys):
    tpl, proj = world
    write(proj, {"MANUAL.md": "# Something else entirely\n"})
    commit(proj, "ours")
    code, out, _ = run(capsys, "check", "--project", str(proj), "--template", str(tpl))
    assert "MANUAL.md" in section(out, "Conflicts")
    assert "## Shared rules" in out


@pytest.mark.parametrize("setup, message", [
    (lambda proj: git(proj, "switch", "-q", "main"), "new branch"),
    (lambda proj: (proj / "proj.txt").write_text("dirty\n"), "uncommitted"),
])
def test_apply_refuses_main_and_a_dirty_tree(world, capsys, setup, message):
    tpl, proj = world
    setup(proj)
    before = snapshot(proj)
    code, _, err = run(capsys, "apply", "--project", str(proj), "--template", str(tpl))
    assert code == 2 and message in err
    assert snapshot(proj) == before


def test_apply_refuses_the_template_itself(world, capsys):
    tpl, _ = world
    git(tpl, "switch", "-q", "-c", "x")
    code, _, err = run(capsys, "apply", "--project", str(tpl), "--template", str(tpl))
    assert code == 2 and "itself" in err


def test_a_symbolic_link_is_never_written_through(world, capsys, tmp_path):
    tpl, proj = world
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "a.txt").write_text("a1\n")
    git(proj, "rm", "-q", "-r", "core")
    (proj / "core").symlink_to(outside, target_is_directory=True)
    commit(proj, "core is a link")
    code, out, _ = run(capsys, "apply", "--project", str(proj), "--template", str(tpl))
    assert "symbolic link" in out
    assert sorted(p.name for p in outside.iterdir()) == ["a.txt"]
    assert (outside / "a.txt").read_text() == "a1\n"


def test_an_older_ref_can_be_named(world, capsys):
    tpl, proj = world
    code, out, _ = run(capsys, "check", "--project", str(proj), "--template", str(tpl), "--ref", "v1.0.0")
    assert "v1.0.0" in out and "core/new.txt" not in out


def test_a_project_can_own_shared_paths(world, capsys):
    tpl, proj = world
    write(proj, {".template/local.toml": 'own = ["core/b.txt", "core/new.txt", "core/old.txt"]\n'})
    commit(proj, "we own three shared paths")
    code, out, _ = run(capsys, "apply", "--project", str(proj), "--template", str(tpl))
    assert code == 0, "the owned conflict is no longer a conflict"
    assert sorted(section(out, "Shared files this project keeps")) == ["core/b.txt", "core/new.txt"]
    assert (proj / "core/b.txt").read_text() == "b1, changed by the project\n"
    assert not (proj / "core/new.txt").exists(), "an owned path is never added"
    assert (proj / "core/old.txt").exists(), "an owned path is never removed"
    assert (proj / "core/a.txt").read_text() == "a2\n"


@pytest.mark.parametrize("text, message", [
    ('own = ["../x"]\n', "unsafe path"),
    ('skip = ["x"]\n', "unknown keys"),
    ('own = "x"\n', "list"),
    ("own = [\n", "local.toml"),
])
def test_a_bad_local_file_is_refused(world, capsys, text, message):
    tpl, proj = world
    write(proj, {".template/local.toml": text})
    commit(proj, "local")
    code, _, err = run(capsys, "check", "--project", str(proj), "--template", str(tpl))
    assert code == 2 and message in err


def test_take_template_must_name_a_real_path(world, capsys):
    tpl, proj = world
    code, _, err = run(capsys, "check", "--project", str(proj), "--template", str(tpl),
                       "--take-template", "proj.txt")
    assert code == 2 and "nothing to take" in err


def test_diff_shows_the_difference(world, capsys):
    tpl, proj = world
    code, out, _ = run(capsys, "diff", "core/b.txt", "--project", str(proj), "--template", str(tpl))
    assert code == 0
    assert "-b1, changed by the project" in out and "+b2" in out


@pytest.mark.parametrize("text, message", [
    ('version = "3.0.0"\ncore = ["../escape"]\n', "unsafe path"),
    ('version = "3.0.0"\ncore = ["/etc/passwd"]\n', "unsafe path"),
    ('version = "3.0.0"\ncroe = ["x"]\n', "unknown keys"),
    ('version = "three"\n', "version"),
    ('version = "3.0.0"\ncore = "x"\n', "list"),
])
def test_a_bad_manifest_is_refused(text, message):
    with pytest.raises(U.Refused, match=message):
        U.parse_manifest(text)


# --- the manifest of this repository -----------------------------------------------

def tracked() -> list[str]:
    return git(REPO, "ls-files").splitlines()


def this_manifest():
    version, rules = U.parse_manifest((REPO / U.MANIFEST).read_text())
    return U.Template(REPO, "working tree", "", version, rules, {}, {})


IN_TEMPLATE = not (REPO / U.INSTALLED).exists()


def test_every_file_has_exactly_one_kind():
    t = this_manifest()
    for path in tracked():
        hits = [kind for kind in U.KINDS if any(Path(path).full_match(p) for p in t.rules[kind])]
        assert len(hits) <= 1, f"{path} matches {hits}: make the lists disjoint"


@pytest.mark.skipif(not IN_TEMPLATE, reason="a project need not hold every file the template lists")
def test_every_pattern_matches_a_file():
    t = this_manifest()
    files = tracked()
    for kind in U.KINDS:
        for pattern in t.rules[kind]:
            assert any(Path(f).full_match(pattern) for f in files), f"{kind} pattern {pattern!r} matches nothing"


def test_core_marked_files_carry_one_block_each():
    t = this_manifest()
    for pattern in t.rules["core_marked"]:
        text = (REPO / pattern).read_text()
        parts = U.split_marked(text)
        assert parts, f"{pattern}: needs exactly one {U.BEGIN} line followed by one {U.END} line"
        assert U.anchor_of(parts[1]).strip()


def test_core_tests_do_not_import_the_project():
    """A core test travels to every project, so it may not depend on the worked example."""
    t = this_manifest()
    project_modules = re.compile(r"^\s*(import|from)\s+(config|panel|latexout|figstyle)\b"
                                 r"|code/run_all\.py|\"run_all\.py\"", re.M)
    for path in tracked():
        if path.startswith("scripts/tests/") and t.kind(path) == "core":
            assert not project_modules.search((REPO / path).read_text()), path


def test_the_tool_and_the_manifest_travel_with_the_core():
    t = this_manifest()
    assert t.kind("scripts/template/upgrade.py") == "core"
    assert t.kind(U.MANIFEST) == "core"
    assert t.kind(U.INSTALLED) == "project"
    assert t.kind(U.LOCAL) == "project"
    assert t.kind("manuscript.tex") == "project" and t.kind("code/config.py") == "project"
