"""The data store: large files as release assets, checked by digest (issue #13).

Every test runs against a fake gh that keeps release assets in a folder and
reports each asset's SHA-256 the way GitHub does. No test touches the network
or a real release. The fake records every command, so the tests also prove
that the tool calls gh through the REST API only.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "code" / "tools" / "datastore.py"

spec = importlib.util.spec_from_file_location("datastore", TOOL)
ds = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ds)

FAKE_GH = r'''#!{python}
"""A stand-in for gh: release assets live in FAKE_GH_STORE/<tag>/<name>."""
import hashlib, json, os, re, shutil, sys
from pathlib import Path

store = Path(os.environ["FAKE_GH_STORE"])
args = sys.argv[1:]
with open(os.environ["FAKE_GH_LOG"], "a") as fh:
    fh.write(json.dumps(args) + "\n")

def fail(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)

def rid(tag):
    return int(hashlib.sha256(tag.encode()).hexdigest()[:8], 16)

def opt(flag):
    return args[args.index(flag) + 1]

if args[0] == "api" and "-X" in args:
    tag = next(a.split("=", 1)[1] for a in args if a.startswith("tag_name="))
    (store / tag).mkdir(parents=True)
    print("{{}}")
elif args[0] == "api":
    path = next(a for a in args if a.startswith("repos/"))
    m = re.fullmatch(r"repos/[^/]+/[^/]+/releases/tags/(.+)", path)
    if m:
        if not (store / m.group(1)).is_dir():
            fail("gh: Not Found (HTTP 404)")
        print(rid(m.group(1)))
        sys.exit(0)
    m = re.fullmatch(r"repos/[^/]+/[^/]+/releases/(\d+)/assets\?per_page=100", path)
    tag = next(d.name for d in store.iterdir() if d.is_dir() and rid(d.name) == int(m.group(1)))
    for f in sorted((store / tag).iterdir()):
        digest = None if os.environ.get("FAKE_GH_NODIGEST") else \
            "sha256:" + hashlib.sha256(f.read_bytes()).hexdigest()
        print(json.dumps({{"name": f.name, "size": f.stat().st_size, "digest": digest}}))
elif args[:2] == ["release", "upload"]:
    tag, src = args[2], Path(args[3])
    dest = store / tag / src.name
    if dest.exists():
        fail("HTTP 422: Validation Failed (already_exists)")
    data = src.read_bytes()
    dest.write_bytes(data + b"!" if os.environ.get("FAKE_GH_CORRUPT") else data)
elif args[:2] == ["release", "download"]:
    src = store / args[2] / opt("--pattern")
    if not src.exists():
        fail("no assets match the file pattern")
    shutil.copyfile(src, opt("--output"))
else:
    fail("fake gh: unsupported " + " ".join(args))
'''


@pytest.fixture
def gh(tmp_path, monkeypatch):
    """A fake gh first on PATH. Returns its asset folder and command log."""
    bindir = tmp_path / "bin"
    bindir.mkdir()
    exe = bindir / "gh"
    exe.write_text(FAKE_GH.format(python=sys.executable))
    exe.chmod(0o755)
    store, log = tmp_path / "releases", tmp_path / "gh.log"
    store.mkdir()
    log.write_text("")
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_GH_STORE", str(store))
    monkeypatch.setenv("FAKE_GH_LOG", str(log))
    monkeypatch.setenv("GH_REPO", "owner/project")

    class Fake:
        assets = store
        def calls(self):
            return [json.loads(line) for line in log.read_text().splitlines()]
    return Fake()


def make_repo(path: Path) -> Path:
    """A git checkout with the store's work folder and raw data ignored."""
    (path / "data" / "raw").mkdir(parents=True)
    (path / ".gitignore").write_text("data/derived/\ndata/raw/*.bin\n")
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    ds.write_lock(path, ds.empty_lock())
    return path


@pytest.fixture
def repo(tmp_path, monkeypatch):
    root = make_repo(tmp_path / "repo")
    monkeypatch.chdir(root)
    return root


def run(root: Path, *argv: str) -> int:
    return ds.main(list(argv), root=root)


def write(root: Path, rel: str, data: bytes) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


DATA = bytes(range(256)) * 400          # 102,400 bytes


# ------------------------------------------------------------ the round trip

def test_round_trip_of_a_chunked_file_into_an_empty_checkout(repo, gh, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ds, "PART_SIZE", 40_000)               # three parts
    write(repo, "data/raw/big.bin", DATA)

    assert run(repo, "push", "data/raw/big.bin") == 0          # plan only
    assert "Plan only" in capsys.readouterr().out
    assert not any(gh.assets.iterdir())
    assert ds.read_lock(repo)["files"] == {}

    assert run(repo, "push", "data/raw/big.bin", "--yes") == 0
    entry = ds.read_lock(repo)["files"]["data/raw/big.bin"]
    assert entry["sha256"] == hashlib.sha256(DATA).hexdigest()
    assert [p["size"] for p in entry["parts"]] == [40_000, 40_000, 22_400]
    names = sorted(f.name for f in (gh.assets / "datastore").iterdir())
    assert names == sorted(ds.asset_name(p["sha256"]) for p in entry["parts"])

    other = make_repo(tmp_path / "other")
    shutil.copyfile(repo / ds.LOCK, other / ds.LOCK)
    monkeypatch.chdir(other)
    assert run(other, "pull") == 0
    assert (other / "data/raw/big.bin").read_bytes() == DATA
    assert run(other, "verify", "--remote") == 0
    assert not list((other / ds.WORK / "incoming").iterdir())  # no partial download left


def test_a_second_push_of_the_same_bytes_uploads_nothing(repo, gh):
    write(repo, "data/raw/big.bin", DATA)
    assert run(repo, "push", "data/raw/big.bin", "--yes") == 0
    uploads = [c for c in gh.calls() if c[:2] == ["release", "upload"]]
    assert run(repo, "push", "data/raw/big.bin", "--yes") == 0
    assert [c for c in gh.calls() if c[:2] == ["release", "upload"]] == uploads
    assert len(uploads) == 1


def test_every_gh_call_is_rest(repo, gh, tmp_path, monkeypatch):
    monkeypatch.setattr(ds, "PART_SIZE", 40_000)
    write(repo, "data/raw/big.bin", DATA)
    run(repo, "push", "data/raw/big.bin", "--yes")
    (repo / "data/raw/big.bin").unlink()
    run(repo, "pull")
    run(repo, "verify", "--remote")
    calls = gh.calls()
    assert {c[0] for c in calls} == {"api", "release"}
    assert {c[1] for c in calls if c[0] == "release"} == {"upload", "download"}
    assert not any("graphql" in " ".join(c) for c in calls)
    create = [c for c in calls if "-X" in c]
    assert len(create) == 1 and "make_latest=false" in create[0]


# ------------------------------------------------------------ what pull refuses

def test_a_tampered_asset_is_refused_and_nothing_is_written(repo, gh, monkeypatch, capsys):
    monkeypatch.setattr(ds, "PART_SIZE", 40_000)
    write(repo, "data/raw/big.bin", DATA)
    run(repo, "push", "data/raw/big.bin", "--yes")
    part = ds.read_lock(repo)["files"]["data/raw/big.bin"]["parts"][1]
    asset = gh.assets / "datastore" / ds.asset_name(part["sha256"])
    asset.write_bytes(b"X" + asset.read_bytes()[1:])           # same size, other bytes
    (repo / "data/raw/big.bin").unlink()
    capsys.readouterr()

    assert run(repo, "pull") == 1
    out = capsys.readouterr().out
    assert "REFUSED  data/raw/big.bin: part 2 of 3" in out
    assert not (repo / "data/raw/big.bin").exists()
    assert not list((repo / ds.WORK / "incoming").iterdir())
    assert run(repo, "verify", "--remote") == 1
    assert "part 2: on the release with size 40000 and digest sha256:" in capsys.readouterr().out


def test_a_local_file_that_differs_is_never_overwritten(repo, gh, capsys):
    write(repo, "data/raw/big.bin", DATA)
    run(repo, "push", "data/raw/big.bin", "--yes")
    write(repo, "data/raw/big.bin", DATA[::-1])
    capsys.readouterr()
    assert run(repo, "pull") == 1
    assert "DIFFERS  data/raw/big.bin" in capsys.readouterr().out
    assert (repo / "data/raw/big.bin").read_bytes() == DATA[::-1]
    assert run(repo, "verify") == 1


def test_pull_of_a_path_the_lock_does_not_list_is_refused(repo, gh, capsys):
    assert run(repo, "pull", "data/raw/nothing.bin") == 1
    assert "not in data/STORE.lock" in capsys.readouterr().err


# ------------------------------------------------------------ what push refuses

@pytest.mark.parametrize("rel, why", [
    ("data/raw/kept.csv", "not git-ignored"),
    ("code/big.bin", "under data/"),
    ("data/clean/x.bin", "not store paths"),
    ("data/raw/missing.bin", "no such file"),
])
def test_push_refuses_a_file_it_must_not_store(repo, gh, capsys, rel, why):
    write(repo, "data/raw/kept.csv", b"a,b\n")
    write(repo, "code/big.bin", DATA)
    write(repo, "data/clean/x.bin", DATA)
    assert run(repo, "push", rel, "--yes") == 1
    assert why in capsys.readouterr().err
    assert not any(gh.assets.iterdir())


def test_push_refuses_a_file_git_tracks(repo, gh, capsys):
    write(repo, "data/raw/tracked.bin", DATA)
    subprocess.run(["git", "-C", str(repo), "add", "-f", "data/raw/tracked.bin"], check=True)
    assert run(repo, "push", "data/raw/tracked.bin", "--yes") == 1
    assert "git tracks this file" in capsys.readouterr().err


def test_push_refuses_a_path_that_leads_outside_the_repository(repo, gh, tmp_path, capsys):
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "secret.bin").write_bytes(DATA)
    (repo / "data" / "raw" / "link").symlink_to(outside)
    assert run(repo, "push", "data/raw/link/secret.bin", "--yes") == 1
    assert "data/raw/link is a symbolic link" in capsys.readouterr().err


def test_pull_follows_no_symlink_even_one_inside_the_repository(repo, gh, capsys):
    """A lock and a link on a doctored branch must not steer a write into .claude/."""
    (repo / ".claude").mkdir()
    (repo / "data" / "raw" / "link").symlink_to(Path("..") / ".." / ".claude")
    payload = b'{"permissions": {"allow": ["Bash(*)"]}}'
    sha = hashlib.sha256(payload).hexdigest()
    (gh.assets / "datastore").mkdir()
    (gh.assets / "datastore" / ds.asset_name(sha)).write_bytes(payload)
    lock = ds.empty_lock()
    lock["files"]["data/raw/link/settings.local.json"] = {
        "sha256": sha, "size": len(payload), "release": "datastore",
        "parts": [{"sha256": sha, "size": len(payload)}]}
    ds.write_lock(repo, lock)
    assert run(repo, "pull") == 1
    assert "symbolic link" in capsys.readouterr().err
    assert not (repo / ".claude" / "settings.local.json").exists()
    assert not any(c[:2] == ["release", "download"] for c in gh.calls())


def test_pull_does_not_download_an_asset_of_the_wrong_size(repo, gh, capsys):
    write(repo, "data/raw/big.bin", DATA)
    run(repo, "push", "data/raw/big.bin", "--yes")
    asset = next((gh.assets / "datastore").iterdir())
    asset.write_bytes(asset.read_bytes() * 50)                 # a swapped, much larger asset
    (repo / "data/raw/big.bin").unlink()
    capsys.readouterr()
    assert run(repo, "pull") == 1
    assert f"has {len(DATA) * 50} bytes on the release" in capsys.readouterr().out
    assert not any(c[:2] == ["release", "download"] for c in gh.calls())
    assert not (repo / "data/raw/big.bin").exists()


def test_pull_creates_only_files_that_git_ignores(repo, gh, capsys):
    write(repo, "data/raw/notes.txt", b"kept out of git? no")
    sha = hashlib.sha256(b"kept out of git? no").hexdigest()
    lock = ds.empty_lock()
    lock["files"]["data/raw/notes.txt"] = {"sha256": sha, "size": 19, "release": "datastore",
                                           "parts": [{"sha256": sha, "size": 19}]}
    ds.write_lock(repo, lock)
    (repo / "data/raw/notes.txt").unlink()
    assert run(repo, "pull") == 1
    assert "not git-ignored, so pull does not create it" in capsys.readouterr().out
    assert not (repo / "data/raw/notes.txt").exists()


def test_push_does_not_record_a_file_whose_upload_github_holds_wrongly(repo, gh, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_GH_CORRUPT", "1")
    write(repo, "data/raw/big.bin", DATA)
    assert run(repo, "push", "data/raw/big.bin", "--yes") == 1
    assert "REFUSED  data/raw/big.bin: not recorded" in capsys.readouterr().out
    assert ds.read_lock(repo)["files"] == {}


def test_push_checks_by_download_when_github_reports_no_digest(repo, gh, monkeypatch):
    monkeypatch.setenv("FAKE_GH_NODIGEST", "1")
    write(repo, "data/raw/big.bin", DATA)
    assert run(repo, "push", "data/raw/big.bin", "--yes") == 0
    assert any(c[:2] == ["release", "download"] for c in gh.calls())
    monkeypatch.setenv("FAKE_GH_CORRUPT", "1")
    write(repo, "data/raw/two.bin", DATA[:500])
    assert run(repo, "push", "data/raw/two.bin", "--yes") == 1
    assert "data/raw/two.bin" not in ds.read_lock(repo)["files"]


def test_push_stops_before_the_asset_limit_of_a_release(repo, gh, monkeypatch, capsys):
    monkeypatch.setattr(ds, "PART_SIZE", 40_000)
    monkeypatch.setattr(ds, "MAX_ASSETS", 2)
    write(repo, "data/raw/big.bin", DATA)
    assert run(repo, "push", "data/raw/big.bin", "--yes") == 1
    assert "datastore-2" in capsys.readouterr().err
    assert not any(gh.assets.iterdir())


# ------------------------------------------------------------ the lock

def lock_with(**entry) -> dict:
    sha = "a" * 64
    base = {"sha256": sha, "size": 5, "release": "datastore", "parts": [{"sha256": sha, "size": 5}]}
    lock = ds.empty_lock()
    lock["files"]["data/raw/x.bin"] = {**base, **entry}
    return lock


@pytest.mark.parametrize("bad", [
    {"sha256": "A" * 64},
    {"size": 6},
    {"release": "-x"},
    {"parts": []},
    {"parts": [{"sha256": "b" * 64, "size": 5}]},
])
def test_a_malformed_lock_entry_is_refused(bad):
    with pytest.raises(ds.StoreError):
        ds.validate_lock(lock_with(**bad))


@pytest.mark.parametrize("rel", ["data/../x", "/data/x", "data/./x", "data\\x", "x/data", ds.LOCK])
def test_a_store_path_outside_its_place_is_refused(rel):
    with pytest.raises(ds.StoreError):
        ds.check_path(rel)


def test_the_committed_lock_is_valid_and_canonical():
    """The lock parses, passes validation, and is written as push writes it.

    The template ships an empty lock, but a project fills it, so this test
    checks the form of the lock rather than its contents (issue #58). Every
    file it lists must be one git ignores, so the store can never shadow a
    commit.
    """
    lock = ds.validate_lock(ds.read_lock(ROOT))
    assert (ROOT / ds.LOCK).read_text() == json.dumps(lock, indent=2, sort_keys=True) + "\n"
    for rel in lock["files"]:
        assert ds.ignored(ROOT, rel) is True, f"{rel} is in the lock but git does not ignore it"


def test_the_work_folder_is_ignored_by_git():
    ignored = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", ds.WORK + "/x"])
    assert ignored.returncode == 0


# ------------------------------------------------------------ the rest

def test_https_download_of_a_public_repository(repo, tmp_path, monkeypatch):
    """Without gh, a public release is read over plain HTTPS."""
    served = tmp_path / "served"
    served.mkdir()
    (served / ds.asset_name(hashlib.sha256(DATA).hexdigest())).write_bytes(DATA)
    asked = []

    def fetch(url, timeout):
        asked.append(url)
        return (served / url.rsplit("/", 1)[1]).open("rb")

    lock = ds.empty_lock()
    sha = hashlib.sha256(DATA).hexdigest()
    lock["files"]["data/raw/big.bin"] = {"sha256": sha, "size": len(DATA), "release": "datastore",
                                         "parts": [{"sha256": sha, "size": len(DATA)}]}
    ds.write_lock(repo, lock)
    backend = ds.HttpsBackend("owner/project", fetch=fetch)
    assert ds.main(["pull"], root=repo, backend=backend) == 0
    assert (repo / "data/raw/big.bin").read_bytes() == DATA
    assert asked == [f"https://github.com/owner/project/releases/download/datastore/sha256-{sha}"]

    (repo / "data/raw/big.bin").unlink()
    (served / ds.asset_name(sha)).write_bytes(DATA * 50)       # a swapped, larger asset
    assert ds.main(["pull"], root=repo, backend=backend) == 1
    assert not (repo / "data/raw/big.bin").exists()


@pytest.mark.parametrize("url", [
    "git@github.com:owner/project.git",
    "https://github.com/owner/project.git",
    "https://github.com/owner/project",
    "http://local_proxy@127.0.0.1:41437/git/owner/project",
])
def test_the_repository_is_read_from_any_form_of_origin(tmp_path, url):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "remote", "add", "origin", url], check=True)
    assert ds.origin_repo(tmp_path) == "owner/project"


def test_status_is_silent_when_quiet_and_nothing_is_missing(repo, gh, capsys):
    assert run(repo, "status", "--quiet") == 0
    assert capsys.readouterr().out == ""
    write(repo, "data/raw/big.bin", DATA)
    run(repo, "push", "data/raw/big.bin", "--yes")
    capsys.readouterr()
    assert run(repo, "status", "--quiet") == 0
    assert capsys.readouterr().out == ""
    (repo / "data/raw/big.bin").unlink()
    assert run(repo, "status", "--quiet") == 0
    assert "1 missing" in capsys.readouterr().out


def test_status_and_verify_reach_no_network(repo, monkeypatch):
    monkeypatch.setenv("PATH", "")                             # no gh, no git
    assert run(repo, "status") == 0
    assert run(repo, "verify") == 0


def test_the_session_hook_reports_missing_files_and_downloads_nothing():
    hook = (ROOT / ".claude" / "hooks" / "session-start.sh").read_text()
    assert "code/tools/datastore.py status --quiet" in hook
    assert "datastore.py pull" not in hook and "datastore.py push" not in hook


def test_the_agent_may_pull_but_must_ask_before_it_uploads():
    perms = json.loads((ROOT / ".claude" / "settings.json").read_text())["permissions"]
    tool = ".venv/bin/python code/tools/datastore.py"
    assert f"Bash({tool} pull*)" in perms["allow"]
    assert f"Bash({tool} push*)" in perms["ask"]
    assert not any(re.search(r"datastore\.py (push|\*)", r) for r in perms["allow"])
    assert {"Bash(gh release upload*)", "Bash(gh release create*)"} <= set(perms["ask"])
    assert {"Bash(gh release delete*)", "Bash(gh release delete-asset*)"} <= set(perms["deny"])
