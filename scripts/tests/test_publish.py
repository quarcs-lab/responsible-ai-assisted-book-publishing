"""The publish tool: it copies build/site into the public checkout and never loses a fix made there (issue #15).

Each test copies the fixture book into a temporary folder and makes the public
checkout that its book.yml names (../fixture-site) with `git init`, so the tool
meets a real checkout and nothing outside the temporary folder is touched.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import nbformat
import pytest

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "scripts" / "tests" / "fixtures" / "book"
PUBLISH = REPO / "code" / "tools" / "publish.py"
sys.path.insert(0, str(REPO / "code"))
import chapters as CH  # noqa: E402


def assemble(root: Path) -> None:
    book = CH.load(root)
    (root / "notebooks").mkdir(exist_ok=True)
    for slug in book.slugs():
        nbformat.write(CH.build(root, book, slug), root / "notebooks" / f"{slug}.ipynb")
    r = subprocess.run([sys.executable, str(REPO / "code" / "06_assemble.py"), "--root", str(root)],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


def publish(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(PUBLISH), *args, "--root", str(root)],
                          capture_output=True, text=True, timeout=120)


def snapshot(folder: Path) -> dict[str, bytes]:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*"))
            if p.is_file() and ".git" not in p.relative_to(folder).parts}


@pytest.fixture
def world(tmp_path):
    root = tmp_path / "book"
    shutil.copytree(FIXTURE, root)
    for p in ("notebooks", "build"):
        shutil.rmtree(root / p, ignore_errors=True)
    assemble(root)
    site = tmp_path / "fixture-site"
    site.mkdir()
    subprocess.run(["git", "init", "-q", str(site)], check=True)
    return root, site


def record(site: Path) -> dict[str, str]:
    return json.loads((site / ".book-publish.json").read_text())["files"]


def test_the_first_publish_writes_the_build_and_records_every_file(world):
    root, site = world
    r = publish(root, "site")
    assert r.returncode == 0, r.stdout + r.stderr
    assert snapshot(site) == {**snapshot(root / "build" / "site"), ".book-publish.json": (site / ".book-publish.json").read_bytes()}
    assert set(record(site)) == set(snapshot(root / "build" / "site"))
    assert "git -C" in r.stdout and "quarto publish gh-pages" in r.stdout


def test_a_second_publish_of_the_same_build_changes_nothing(world):
    root, site = world
    publish(root, "site")
    before = snapshot(site)
    r = publish(root, "site")
    assert r.returncode == 0 and "nothing to do" in r.stdout
    assert snapshot(site) == before


def test_check_reports_and_writes_nothing(world):
    root, site = world
    r = publish(root, "site", "--check")
    assert r.returncode == 0 and "would write" in r.stdout and "+ index.qmd" in r.stdout
    assert snapshot(site) == {}


@pytest.mark.parametrize("how,said", [
    (lambda s: (s / "index.qmd").write_text((s / "index.qmd").read_text() + "\nA fix by hand.\n"), "changed by hand"),
    (lambda s: (s / "license.qmd").unlink(), "deleted by hand"),
])
def test_a_fix_made_by_hand_stops_the_publish_and_nothing_is_written(world, how, said):
    root, site = world
    publish(root, "site")
    how(site)
    (root / "src" / "disclosure.qmd").write_text((root / "src" / "disclosure.qmd").read_text() + "\nNew text.\n")
    assemble(root)
    before = snapshot(site)
    r = publish(root, "site")
    assert r.returncode == 1 and "STOPPED" in r.stdout and said in r.stdout
    assert "Port each fix back" in r.stdout
    assert snapshot(site) == before                       # not even the unrelated change went out


def test_a_fix_ported_back_to_the_source_goes_through(world):
    root, site = world
    publish(root, "site")
    (site / "index.qmd").write_text((site / "index.qmd").read_text() + "\nA fix by hand.\n")
    (root / "src" / "index.qmd").write_text((root / "src" / "index.qmd").read_text() + "\nA fix by hand.\n")
    assemble(root)
    r = publish(root, "site")
    assert r.returncode == 0 and "updated .book-publish.json" in r.stdout, r.stdout
    assert record(site)["index.qmd"] == hashlib.sha256((site / "index.qmd").read_bytes()).hexdigest()
    assert publish(root, "site").stdout.endswith("nothing to do\n")


def test_a_file_the_tool_did_not_write_is_left_alone(world):
    root, site = world
    (site / "CNAME").write_text("book.example.org\n")
    (site / ".github" / "workflows").mkdir(parents=True)
    (site / ".github" / "workflows" / "pages.yml").write_text("name: pages\n")
    publish(root, "site")
    assert (site / "CNAME").read_text() == "book.example.org\n"
    assert "CNAME" not in record(site) and ".github/workflows/pages.yml" not in record(site)


def test_a_foreign_file_in_the_way_stops_the_publish(world):
    root, site = world
    (site / "README.md").write_text("# A README written in the public repository\n")
    r = publish(root, "site")
    assert r.returncode == 1 and "Not written by this tool" in r.stdout and "README.md" in r.stdout
    assert snapshot(site) == {"README.md": b"# A README written in the public repository\n"}


def test_a_chapter_removed_from_the_book_leaves_the_site(world):
    root, site = world
    publish(root, "site")
    assert (site / "notebooks" / "ch02-beta.ipynb").exists()
    yml = root / "book.yml"
    yml.write_text(yml.read_text().replace("chapters: [ch01-alpha, ch02-beta]", "chapters: [ch01-alpha]"))
    (root / "notebooks" / "ch02-beta.ipynb").unlink()
    assemble(root)
    r = publish(root, "site")
    assert r.returncode == 0 and "- notebooks/ch02-beta.ipynb" in r.stdout
    assert not (site / "notebooks" / "ch02-beta.ipynb").exists()
    assert "notebooks/ch02-beta.ipynb" not in record(site)


def test_a_hand_edited_file_is_never_removed(world):
    root, site = world
    publish(root, "site")
    (site / "notebooks" / "ch02-beta.ipynb").write_text("{}\n")
    yml = root / "book.yml"
    yml.write_text(yml.read_text().replace("chapters: [ch01-alpha, ch02-beta]", "chapters: [ch01-alpha]"))
    assemble(root)
    r = publish(root, "site")
    assert r.returncode == 1 and "notebooks/ch02-beta.ipynb (changed by hand)" in r.stdout
    assert (site / "notebooks" / "ch02-beta.ipynb").read_text() == "{}\n"


def test_a_symbolic_link_in_the_checkout_is_refused(world, tmp_path):
    root, site = world
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (site / "_includes").symlink_to(elsewhere, target_is_directory=True)
    r = publish(root, "site")
    assert r.returncode == 1 and "symbolic link" in r.stdout
    assert list(elsewhere.iterdir()) == []


def test_a_record_that_names_a_path_outside_the_checkout_is_refused(world, tmp_path):
    root, site = world
    publish(root, "site")
    outside = tmp_path / "outside.txt"
    outside.write_text("keep me\n")
    data = json.loads((site / ".book-publish.json").read_text())
    data["files"]["../outside.txt"] = hashlib.sha256(b"keep me\n").hexdigest()
    (site / ".book-publish.json").write_text(json.dumps(data))
    r = publish(root, "site")
    assert r.returncode == 1 and "would never write" in r.stdout
    assert outside.read_text() == "keep me\n"


@pytest.mark.parametrize("rel", ["../outside.txt", "/etc/hosts", ".git/config", ".GIT/config", ".Git/hooks/pre-commit",
                                 "notebooks/.git/config", "a/./b", "a//b", "_SITE/index.html", ".Book-Publish.json",
                                 "a\\b", "C:/x", ""])
def test_a_path_the_tool_must_never_touch_is_refused(rel):
    sys.path.insert(0, str(PUBLISH.parent))
    import publish as P
    assert not P.safe(rel)


def test_a_record_that_names_a_git_file_in_another_case_is_refused(world):
    root, site = world
    publish(root, "site")
    hook = site / ".git" / "description"
    data = json.loads((site / ".book-publish.json").read_text())
    data["files"][".GIT/description"] = hashlib.sha256(hook.read_bytes()).hexdigest()
    (site / ".book-publish.json").write_text(json.dumps(data))
    before = hook.read_bytes()
    r = publish(root, "site")
    assert r.returncode == 1 and "would never write" in r.stdout
    assert hook.read_bytes() == before


def test_it_needs_a_build_and_a_git_checkout(world):
    root, site = world
    shutil.rmtree(site / ".git")
    r = publish(root, "site")
    assert r.returncode == 1 and "is not a git checkout" in r.stderr
    subprocess.run(["git", "init", "-q", str(site)], check=True)
    shutil.rmtree(root / "build")
    r = publish(root, "site")
    assert r.returncode == 1 and "run code/run_all.py first" in r.stderr


@pytest.mark.parametrize("args", [[], ["wiki"], ["site", "--to", "/tmp"], ["hub", "--from", "/tmp"]])
def test_a_usage_error_exits_two(args):
    r = subprocess.run([sys.executable, str(PUBLISH), *args], capture_output=True, text=True)
    assert r.returncode == 2 and "usage" in r.stderr


def test_every_outward_step_of_a_publish_asks_first():
    perms = json.loads((REPO / ".claude" / "settings.json").read_text())["permissions"]
    for rule in ["Bash(.venv/bin/python code/tools/publish.py site)",
                 "Bash(.venv/bin/python code/tools/publish.py site --root*)",
                 "Bash(.venv/bin/python code/tools/publish.py hub)",
                 "Bash(.venv/bin/python code/tools/publish.py hub --root*)",
                 "Bash(git -C ../*)", "Bash(quarto publish*)"]:
        assert rule in perms["ask"], rule
    allowed = [r for r in perms["allow"] if "publish" in r or "git -C" in r]
    assert allowed == ["Bash(.venv/bin/python code/tools/publish.py site --check)",
                       "Bash(.venv/bin/python code/tools/publish.py hub --check)"]


def test_the_hub_publishes_into_its_own_checkout_under_the_same_rules(world):
    root, site = world
    hub = site.parent / "fixture-hub"
    hub.mkdir()
    subprocess.run(["git", "init", "-q", str(hub)], check=True)
    r = publish(root, "hub")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (hub / "llms.txt").read_bytes() == (root / "build" / "hub" / "llms.txt").read_bytes()
    assert "ai/book.json" in record(hub) and snapshot(site) == {}      # the site checkout is untouched
    assert publish(root, "hub").stdout.endswith("nothing to do\n")
    (hub / "llms.txt").write_text("# A fix by hand\n")
    r = publish(root, "hub")
    assert r.returncode == 1 and "llms.txt (changed by hand)" in r.stdout
