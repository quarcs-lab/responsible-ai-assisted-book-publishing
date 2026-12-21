"""Large inputs and heavy results as GitHub Release assets, checked by digest (issue #13).

A file too large for git is kept as one or more assets of a GitHub Release.
The committed file data/STORE.lock records, for each such file, its path, its
SHA-256, and the digest of every part. The lock, not the release, is the
authority: a change to it is read in a pull request like any other change, and
no byte reaches the working tree unless its digest is the one the lock records.

    .venv/bin/python code/tools/datastore.py status              # what the lock lists and what is here; no network
    .venv/bin/python code/tools/datastore.py verify              # rehash every local file against the lock
    .venv/bin/python code/tools/datastore.py verify --remote     # and check that the release holds every part
    .venv/bin/python code/tools/datastore.py pull [PATH ...]     # fetch what is missing, verified before it lands
    .venv/bin/python code/tools/datastore.py push PATH ...       # plan only: what would be uploaded
    .venv/bin/python code/tools/datastore.py push PATH ... --yes # upload, confirm, then write the lock

Rules the code keeps:

- Every asset is named by its content, `sha256-<hex>`, so one name always means
  the same bytes, a second push of the same file uploads nothing, and an old
  lock on an old commit still finds its files.
- `pull` downloads into data/derived/_datastore/, checks every part and the
  whole file, and only then moves the file into place. It never overwrites a
  local file: one that differs from the lock is reported and left alone. It
  creates only files that git ignores, and it refuses an asset whose size is
  not the one the lock records before reading more than that many bytes.
- `push` uploads and writes data/STORE.lock in the working tree, nothing else.
  The lock reaches `main` only through a reviewed pull request. Without --yes it
  only prints the plan. After uploading, it reads back the SHA-256 that GitHub
  computed for each asset and records a file only if every part matches.
- A store path lies under data/, outside data/clean/ (committed) and outside
  data/derived/_datastore/ (this tool's work folder), and no part of it may be
  a symbolic link, wherever it points. `push` refuses a file that git tracks or
  does not ignore, so the large file itself can never be committed.
- Files of 2000 MiB or more are split into parts, because one release asset must
  be under 2 GiB. A release holds at most 1000 assets; `push` refuses to pass
  that limit and says to name a new release in the lock.
- Every call to gh uses the REST API (`gh api`, `gh release upload|download`),
  never GraphQL, which the GitHub proxy of a Claude cloud session rejects.
  Without gh, `pull --via https` downloads from a public repository with the
  standard library alone.

This file imports nothing from code/, so it runs before the pipeline exists.
"""
from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCK = "data/STORE.lock"
WORK = "data/derived/_datastore"            # git-ignored: downloads, uploads, the hash memo
DEFAULT_RELEASE = "datastore"
FORMAT = 1
PART_SIZE = 2000 * 1024 * 1024              # under the 2 GiB limit of one release asset
MAX_ASSETS = 1000                           # GitHub's limit for one release
BLOCK = 1 << 20

HEX = re.compile(r"[0-9a-f]{64}")
TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9_.-]+")

NOTES = ("Data assets of this repository, kept out of git. Each asset is named by the "
         "SHA-256 of its bytes, and data/STORE.lock on the default branch says which file "
         "each one belongs to. Managed by code/tools/datastore.py: do not upload, rename "
         "or delete assets by hand, because an older commit may still need them.")


class StoreError(Exception):
    """A refusal the user has to act on; printed without a traceback."""


# ---------------------------------------------------------------- the lock

def empty_lock() -> dict:
    return {"format": FORMAT, "repo": None, "release": DEFAULT_RELEASE, "files": {}}


def check_path(rel: str) -> str:
    """A store path: relative, POSIX, under data/, and not a place the
    repository or this tool owns."""
    if not isinstance(rel, str) or "\\" in rel or rel.startswith("/") or not rel.startswith("data/"):
        raise StoreError(f"{rel!r}: a store path is relative, with forward slashes, and lies under data/")
    if any(part in ("", ".", "..") for part in rel.split("/")):
        raise StoreError(f"{rel!r}: a store path has no empty, '.' or '..' part")
    if rel == LOCK or rel.startswith((WORK + "/", "data/clean/")):
        raise StoreError(f"{rel!r}: data/clean/, {WORK}/ and the lock itself are not store paths")
    return rel


def check_tag(tag: str) -> str:
    if not isinstance(tag, str) or not TAG.fullmatch(tag):
        raise StoreError(f"{tag!r}: a release tag is letters, digits, '.', '_' and '-', "
                         "and starts with a letter or a digit")
    return tag


def validate_lock(lock: dict) -> dict:
    if not isinstance(lock, dict) or lock.get("format") != FORMAT:
        raise StoreError(f"{LOCK}: format {lock.get('format') if isinstance(lock, dict) else '?'} "
                         f"is not {FORMAT}; this tool cannot read it")
    repo = lock.get("repo")
    if repo is not None and not (isinstance(repo, str) and REPO.fullmatch(repo)):
        raise StoreError(f"{LOCK}: repo {repo!r} is not owner/name")
    check_tag(lock.get("release", DEFAULT_RELEASE))
    files = lock.get("files")
    if not isinstance(files, dict):
        raise StoreError(f"{LOCK}: 'files' is not a mapping")
    for rel, entry in files.items():
        check_path(rel)
        if not isinstance(entry, dict) or not HEX.fullmatch(str(entry.get("sha256", ""))):
            raise StoreError(f"{LOCK}: {rel}: sha256 is not 64 lowercase hex digits")
        check_tag(entry.get("release"))
        parts = entry.get("parts")
        if not isinstance(parts, list) or not parts:
            raise StoreError(f"{LOCK}: {rel}: no parts")
        for part in parts:
            if (not isinstance(part, dict) or not HEX.fullmatch(str(part.get("sha256", "")))
                    or not isinstance(part.get("size"), int) or part["size"] <= 0):
                raise StoreError(f"{LOCK}: {rel}: a part needs a sha256 and a positive size")
        if entry.get("size") != sum(p["size"] for p in parts):
            raise StoreError(f"{LOCK}: {rel}: size is not the sum of its parts")
        if len(parts) == 1 and parts[0]["sha256"] != entry["sha256"]:
            raise StoreError(f"{LOCK}: {rel}: a file of one part has the digest of that part")
    return lock


def read_lock(root: Path) -> dict:
    path = root / LOCK
    if not path.exists():
        return empty_lock()
    try:
        lock = json.loads(path.read_text())
    except ValueError as exc:
        raise StoreError(f"{LOCK}: not valid JSON ({exc})") from None
    return validate_lock(lock)


def write_lock(root: Path, lock: dict) -> None:
    validate_lock(lock)
    path = root / LOCK
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n")
    os.replace(tmp, path)


def asset_name(sha: str) -> str:
    return f"sha256-{sha}"


# ---------------------------------------------------------------- local files

def target(root: Path, rel: str) -> Path:
    """The working-tree path of a store path. No part of it may be a symbolic
    link, wherever the link points: a link inside the repository could
    otherwise steer a write from data/ into .claude/ or .git/."""
    path = root
    for part in check_path(rel).split("/"):
        path = path / part
        if path.is_symlink():
            raise StoreError(f"{rel}: {path.relative_to(root).as_posix()} is a symbolic link, "
                             "and a store path follows none")
    return path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(BLOCK), b""):
            h.update(block)
    return h.hexdigest()


def digest_parts(path: Path, part_size: int) -> tuple[str, int, list[dict]]:
    """The digest of the whole file and of each part, in one read."""
    whole, part, size, parts = hashlib.sha256(), hashlib.sha256(), 0, []
    with path.open("rb") as fh:
        while block := fh.read(min(BLOCK, part_size - size)):
            whole.update(block)
            part.update(block)
            size += len(block)
            if size == part_size:
                parts.append({"sha256": part.hexdigest(), "size": size})
                part, size = hashlib.sha256(), 0
    if size:
        parts.append({"sha256": part.hexdigest(), "size": size})
    return whole.hexdigest(), sum(p["size"] for p in parts), parts


class Memo:
    """Digests of local files, reused while size and mtime are unchanged.
    `status` and `pull` use it; `verify` always rehashes."""

    def __init__(self, root: Path):
        self.path = root / WORK / "hashes.json"
        try:
            self.data = json.loads(self.path.read_text())
        except (OSError, ValueError):
            self.data = {}

    def get(self, rel: str, path: Path) -> str | None:
        st, rec = path.stat(), self.data.get(rel)
        if rec and rec.get("size") == st.st_size and rec.get("mtime_ns") == st.st_mtime_ns:
            return rec.get("sha256")
        return None

    def put(self, rel: str, path: Path, sha: str) -> None:
        st = path.stat()
        self.data[rel] = {"size": st.st_size, "mtime_ns": st.st_mtime_ns, "sha256": sha}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(self.data, indent=1, sort_keys=True) + "\n")
        os.replace(tmp, self.path)


def local_state(root: Path, rel: str, entry: dict, memo: Memo, *, hash_now: bool,
                rehash: bool = False) -> str:
    """ok, unverified, missing or differs. Without hash_now nothing is read,
    so a file changed since its last hash is 'unverified'."""
    path = target(root, rel)
    if not path.exists():
        return "missing"
    if not path.is_file() or path.stat().st_size != entry["size"]:
        return "differs"
    sha = None if rehash else memo.get(rel, path)
    if sha is None and hash_now:
        sha = sha256_file(path)
        memo.put(rel, path, sha)
    if sha is None:
        return "unverified"
    return "ok" if sha == entry["sha256"] else "differs"


def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def tracked(root: Path, rel: str) -> bool:
    return git(root, "ls-files", "--error-unmatch", "--", rel).returncode == 0


def ignored(root: Path, rel: str) -> bool | None:
    """True or False, or None when root is not a git checkout."""
    code = git(root, "check-ignore", "-q", "--", rel).returncode
    return {0: True, 1: False}.get(code)


def origin_repo(root: Path) -> str | None:
    """owner/name from the origin remote, whether it is an SSH, an HTTPS or a
    proxy URL (a cloud session clones through a local proxy)."""
    r = git(root, "remote", "get-url", "origin")
    m = re.search(r"([A-Za-z0-9][A-Za-z0-9_.-]*)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$", r.stdout.strip())
    return f"{m.group(1)}/{m.group(2)}" if r.returncode == 0 and m else None


def resolve_repo(root: Path, lock: dict) -> str:
    repo = lock.get("repo") or os.environ.get("GH_REPO") or origin_repo(root)
    if not repo or not REPO.fullmatch(repo):
        raise StoreError(f"cannot tell which repository holds the store; set \"repo\" in {LOCK}")
    return repo


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1000:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1000
    return f"{n:.1f} TB"


# ---------------------------------------------------------------- where the assets live

class GhBackend:
    """GitHub Releases through the gh CLI, REST calls only."""

    def __init__(self, repo: str, gh: str = "gh"):
        self.repo, self.gh = repo, gh
        self._listed: dict[str, dict] = {}

    def _run(self, *args: str) -> subprocess.CompletedProcess:
        try:
            return subprocess.run([self.gh, *args], capture_output=True, text=True)
        except FileNotFoundError:
            raise StoreError("gh is not installed; use --via https for a public repository") from None

    def release_id(self, tag: str) -> int | None:
        r = self._run("api", f"repos/{self.repo}/releases/tags/{check_tag(tag)}", "--jq", ".id")
        if r.returncode == 0:
            return int(r.stdout.strip())
        if "404" in r.stderr or "Not Found" in r.stderr:
            return None
        raise StoreError(f"gh could not read release {tag} of {self.repo}: {r.stderr.strip()}")

    def assets(self, tag: str) -> dict[str, tuple[int, str | None]] | None:
        """name -> (size, digest) for every asset, or None if there is no such release."""
        rid = self.release_id(tag)
        if rid is None:
            return None
        r = self._run("api", "--paginate", f"repos/{self.repo}/releases/{rid}/assets?per_page=100",
                      "--jq", ".[] | {name, size, digest}")
        if r.returncode:
            raise StoreError(f"gh could not list the assets of {tag}: {r.stderr.strip()}")
        out = {}
        for line in filter(str.strip, r.stdout.splitlines()):
            a = json.loads(line)
            out[a["name"]] = (a["size"], a.get("digest"))
        return out

    def create(self, tag: str) -> None:
        r = self._run("api", "-X", "POST", f"repos/{self.repo}/releases",
                      "-f", f"tag_name={check_tag(tag)}", "-f", "name=Data store",
                      "-f", f"body={NOTES}", "-f", "make_latest=false")
        if r.returncode:
            raise StoreError(f"gh could not create release {tag}: {r.stderr.strip()}")

    def upload(self, tag: str, path: Path) -> None:
        self._listed.pop(tag, None)
        r = self._run("release", "upload", check_tag(tag), str(path), "--repo", self.repo)
        if r.returncode:
            raise StoreError(f"gh could not upload {path.name}: {r.stderr.strip()}")

    def download(self, tag: str, name: str, dest: Path, size: int) -> None:
        """Download one asset, after checking that the release lists it with
        the size the lock records, so a swapped asset cannot fill the disk."""
        if tag not in self._listed:
            self._listed[tag] = self.assets(tag) or {}
        listed = self._listed[tag].get(name)
        if listed is None:
            raise StoreError(f"{name[:19]}... is not on release {tag}")
        if listed[0] != size:
            raise StoreError(f"{name[:19]}... has {listed[0]} bytes on the release, not the {size} "
                             "the lock records; not downloaded")
        r = self._run("release", "download", check_tag(tag), "--repo", self.repo,
                      "--pattern", name, "--output", str(dest))
        if r.returncode:
            raise StoreError(f"gh could not download {name}: {r.stderr.strip()}")


class HttpsBackend:
    """Download only, from a public repository, with the standard library."""

    def __init__(self, repo: str, fetch=urllib.request.urlopen):
        self.repo, self.fetch = repo, fetch

    def url(self, tag: str, name: str) -> str:
        return f"https://github.com/{self.repo}/releases/download/{check_tag(tag)}/{name}"

    def download(self, tag: str, name: str, dest: Path, size: int) -> None:
        """Download one asset, reading at most one byte more than the lock
        records, so a swapped asset cannot fill the disk."""
        url = self.url(tag, name)
        try:
            with self.fetch(url, timeout=120) as resp, dest.open("wb") as out:
                left = size + 1
                while left and (block := resp.read(min(BLOCK, left))):
                    out.write(block)
                    left -= len(block)
        except (urllib.error.URLError, OSError) as exc:
            raise StoreError(f"could not download {url} ({exc}); a private repository needs gh") from None
        if not left:
            raise StoreError(f"{url} is larger than the {size} bytes the lock records; stopped")

    def assets(self, tag: str):
        raise StoreError("checking the release needs gh; run it without --via https")

    def create(self, tag: str):
        raise StoreError("uploading needs gh")

    upload = create


def make_backend(root: Path, lock: dict, via: str | None):
    repo = resolve_repo(root, lock)
    via = via or ("gh" if shutil.which("gh") else "https")
    return GhBackend(repo) if via == "gh" else HttpsBackend(repo)


# ---------------------------------------------------------------- commands

def status(root: Path, lock: dict, memo: Memo, quiet: bool) -> int:
    files = lock["files"]
    states = {rel: local_state(root, rel, e, memo, hash_now=False) for rel, e in sorted(files.items())}
    missing = [r for r, s in states.items() if s == "missing"]
    differs = [r for r, s in states.items() if s == "differs"]
    if quiet:
        if missing or differs:
            print(f"data store: {len(missing)} missing and {len(differs)} differing of the "
                  f"{len(files)} files in {LOCK}; fetch the missing ones with "
                  ".venv/bin/python code/tools/datastore.py pull")
        return 1 if differs else 0
    if not files:
        print(f"{LOCK} lists no files.")
        return 0
    print(f"{LOCK}: {len(files)} file(s) in {lock.get('repo') or 'the origin repository'}")
    label = {"ok": "ok", "unverified": "present", "missing": "missing", "differs": "DIFFERS"}
    for rel, state in states.items():
        e = files[rel]
        note = {"unverified": "  (changed since last hashed; run verify)",
                "differs": "  (not the bytes the lock records)"}.get(state, "")
        print(f"  {label[state]:8} {rel}  {human(e['size'])}, {len(e['parts'])} part(s){note}")
    if missing:
        print("Fetch the missing files with: .venv/bin/python code/tools/datastore.py pull")
    return 1 if differs else 0


def place(src: Path, dest: Path) -> None:
    """Move a verified file into place, atomically where the filesystem allows."""
    try:
        os.replace(src, dest)
    except OSError as exc:
        if exc.errno != errno.EXDEV:
            raise
        partial = dest.with_name(f".{dest.name}.datastore-partial")
        shutil.copyfile(src, partial)
        os.replace(partial, dest)


def fetch(root: Path, rel: str, entry: dict, backend) -> None:
    dest = target(root, rel)
    work = root / WORK / "incoming"
    work.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=work))
    try:
        assembled, whole = tmp / "assembled", hashlib.sha256()
        n = len(entry["parts"])
        with assembled.open("wb") as out:
            for i, part in enumerate(entry["parts"], 1):
                piece = tmp / f"part{i}"
                backend.download(entry["release"], asset_name(part["sha256"]), piece, part["size"])
                h, size = hashlib.sha256(), 0
                with piece.open("rb") as fh:
                    for block in iter(lambda: fh.read(BLOCK), b""):
                        h.update(block)
                        whole.update(block)
                        out.write(block)
                        size += len(block)
                if h.hexdigest() != part["sha256"] or size != part["size"]:
                    raise StoreError(f"part {i} of {n} is not the bytes the lock records "
                                     f"(got {h.hexdigest()[:12]}..., {size} bytes); nothing was written")
                piece.unlink()
        if whole.hexdigest() != entry["sha256"]:
            raise StoreError("the assembled file is not the bytes the lock records; nothing was written")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            raise StoreError("a file appeared there while downloading; it was left untouched")
        place(assembled, dest)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def pull(root: Path, lock: dict, backend, only: list[str], memo: Memo) -> int:
    files = lock["files"]
    unknown = [p for p in only if p not in files]
    if unknown:
        raise StoreError(f"not in {LOCK}: {', '.join(unknown)}")
    if not files:
        print(f"{LOCK} lists no files; nothing to pull.")
        return 0
    problems = 0
    for rel in only or sorted(files):
        e = files[rel]
        state = local_state(root, rel, e, memo, hash_now=True)
        if state == "ok":
            print(f"  ok       {rel}")
        elif state == "differs":
            problems += 1
            print(f"  DIFFERS  {rel}: the local file is not the one the lock records; left untouched")
        elif ignored(root, rel) is False:
            problems += 1
            print(f"  REFUSED  {rel}: not git-ignored, so pull does not create it; "
                  "a store file is always one git ignores")
        else:
            try:
                fetch(root, rel, e, backend)
            except StoreError as exc:
                problems += 1
                print(f"  REFUSED  {rel}: {exc}")
                continue
            memo.put(rel, target(root, rel), e["sha256"])
            print(f"  fetched  {rel}  {human(e['size'])}, {len(e['parts'])} part(s), every digest checked")
    memo.save()
    print("Every file is in place." if not problems else f"{problems} file(s) need attention.")
    return 1 if problems else 0


def verify(root: Path, lock: dict, backend, remote: bool, memo: Memo) -> int:
    files, problems = lock["files"], 0
    for rel, e in sorted(files.items()):
        state = local_state(root, rel, e, memo, hash_now=True, rehash=True)
        if state != "ok":
            problems += 1
        print(f"  {'ok' if state == 'ok' else state.upper():8} {rel}")
    memo.save()
    if remote:
        by_release: dict[str, dict | None] = {}
        for rel, e in sorted(files.items()):
            if e["release"] not in by_release:
                by_release[e["release"]] = backend.assets(e["release"])
            have = by_release[e["release"]] or {}
            for i, part in enumerate(e["parts"], 1):
                size, digest = have.get(asset_name(part["sha256"]), (None, None))
                if size is None:
                    why = "missing from the release"
                elif size != part["size"] or digest not in (None, "sha256:" + part["sha256"]):
                    why = f"on the release with size {size} and digest {digest}"
                else:
                    continue
                problems += 1
                print(f"  REMOTE   {rel} part {i}: {why}")
        print(f"Checked {sum(len(e['parts']) for e in files.values())} part(s) on the release.")
    print("Every file matches the lock." if not problems else f"{problems} problem(s).")
    return 1 if problems else 0


def stage_part(src: Path, offset: int, part: dict, outgoing: Path, whole: bool) -> Path:
    """The bytes of one part, in a file named for its digest, ready to upload."""
    staged = outgoing / asset_name(part["sha256"])
    staged.unlink(missing_ok=True)
    if whole:
        try:
            os.link(src, staged)
            return staged
        except OSError:
            pass
    with src.open("rb") as fh, staged.open("wb") as out:
        fh.seek(offset)
        left = part["size"]
        while left and (block := fh.read(min(BLOCK, left))):
            out.write(block)
            left -= len(block)
    return staged


def repo_relative(root: Path, given: str) -> str:
    """A path given on the command line, relative to the current folder or
    absolute, as a path relative to the repository root. Symlinks are not
    followed here; target() refuses one that leads outside."""
    absolute = Path(os.path.abspath(given))
    for base in (Path(os.path.abspath(root)), Path(os.path.realpath(root))):
        if absolute.is_relative_to(base):
            return absolute.relative_to(base).as_posix()
    raise StoreError(f"{given}: not inside the repository")


def push(root: Path, lock: dict, backend, paths: list[str], yes: bool, memo: Memo) -> int:
    release = check_tag(lock.get("release") or DEFAULT_RELEASE)
    plans = []
    for given in paths:
        rel = repo_relative(root, given)
        path = target(root, rel)
        if not path.is_file():
            raise StoreError(f"{rel}: no such file")
        if tracked(root, rel):
            raise StoreError(f"{rel}: git tracks this file; the store is for files kept out of git")
        if ignored(root, rel) is not True:
            raise StoreError(f"{rel}: not git-ignored; add it to .gitignore first, "
                             "so that the file itself can never be committed")
        sha, size, parts = digest_parts(path, PART_SIZE)
        if not size:
            raise StoreError(f"{rel}: empty; an empty file needs no store")
        plans.append((rel, path, sha, size, parts))

    remote = backend.assets(release)
    have = dict(remote or {})
    new = {asset_name(p["sha256"]) for *_, parts in plans for p in parts} - set(have)
    if len(have) + len(new) > MAX_ASSETS:
        raise StoreError(f"release {release} would hold {len(have) + len(new)} assets, over GitHub's "
                         f"limit of {MAX_ASSETS}; set \"release\" in {LOCK} to a new tag, "
                         "such as datastore-2, and push again")
    print(f"Store: {resolve_repo(root, lock)}, release {release}"
          + ("" if remote is not None else " (does not exist yet; it would be created)"))
    for rel, _, sha, size, parts in plans:
        todo = sum(asset_name(p["sha256"]) not in have for p in parts)
        print(f"  {rel}  {human(size)}, {len(parts)} part(s), {todo} to upload, sha256 {sha[:12]}...")
    if not yes:
        print(f"Plan only: nothing was uploaded and {LOCK} is unchanged. Rerun with --yes to upload.")
        return 0

    if remote is None:
        backend.create(release)
        print(f"  created  release {release}")
    outgoing = root / WORK / "outgoing"
    outgoing.mkdir(parents=True, exist_ok=True)
    for rel, path, _, _, parts in plans:
        offset = 0
        for part in parts:
            name = asset_name(part["sha256"])
            if name not in have:
                staged = stage_part(path, offset, part, outgoing, whole=len(parts) == 1)
                try:
                    backend.upload(release, staged)
                finally:
                    staged.unlink(missing_ok=True)
                have[name] = (part["size"], None)
                print(f"  uploaded {name[:19]}... ({human(part['size'])}) for {rel}")
            offset += part["size"]

    # Read back what GitHub holds. A part GitHub reports no digest for is
    # downloaded and hashed instead, so nothing is recorded on trust.
    remote = backend.assets(release) or {}
    problems = recorded = 0
    for rel, _, sha, size, parts in plans:
        bad = []
        for part in parts:
            name = asset_name(part["sha256"])
            got_size, digest = remote.get(name, (None, None))
            if got_size == part["size"] and digest is None:
                probe = outgoing / (name + ".check")
                try:
                    backend.download(release, name, probe, part["size"])
                    digest = "sha256:" + sha256_file(probe)
                finally:
                    probe.unlink(missing_ok=True)
            if got_size != part["size"] or digest != "sha256:" + part["sha256"]:
                bad.append(f"{name[:19]}... holds size {got_size} and digest {digest}")
        if bad:
            problems += 1
            print(f"  REFUSED  {rel}: not recorded, because the release does not hold its bytes: "
                  + "; ".join(bad))
            continue
        lock["files"][rel] = {"sha256": sha, "size": size, "release": release, "parts": parts}
        memo.put(rel, target(root, rel), sha)
        recorded += 1
        print(f"  recorded {rel}")
    if recorded:
        write_lock(root, lock)
        memo.save()
        print(f"{LOCK} updated. Commit it on a branch and open a pull request, "
              "and document each new raw file in data/raw/README.md.")
    return 1 if problems else 0


def main(argv: list[str] | None = None, root: Path = ROOT, backend=None) -> int:
    ap = argparse.ArgumentParser(prog="datastore.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status", help="what the lock lists and what is here; no network")
    s.add_argument("--quiet", action="store_true", help="one line, and only if something is missing")
    v = sub.add_parser("verify", help="rehash every local file against the lock")
    v.add_argument("--remote", action="store_true", help="also check every part on the release")
    p = sub.add_parser("pull", help="fetch missing files, verified before they land")
    p.add_argument("paths", nargs="*")
    u = sub.add_parser("push", help="upload files and record them in the lock")
    u.add_argument("paths", nargs="+")
    u.add_argument("--yes", action="store_true", help="upload; without it, only print the plan")
    for cmd in (v, p, u):
        cmd.add_argument("--via", choices=("gh", "https"), help="gh (default when installed) or https")
    args = ap.parse_args(argv)
    try:
        lock = read_lock(root)
        memo = Memo(root)
        if args.cmd == "status":
            return status(root, lock, memo, args.quiet)
        if args.cmd == "verify" and not args.remote:
            return verify(root, lock, None, False, memo)
        if args.cmd == "pull" and not lock["files"]:
            return pull(root, lock, None, args.paths, memo)
        backend = backend or make_backend(root, lock, args.via)
        if args.cmd == "verify":
            return verify(root, lock, backend, True, memo)
        if args.cmd == "pull":
            return pull(root, lock, backend, args.paths, memo)
        return push(root, lock, backend, args.paths, args.yes, memo)
    except StoreError as exc:
        print(f"datastore: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
