"""Copy the assembled site or hub into its public repository, and never overwrite a fix made there.

    python code/tools/publish.py site --check    say what a publish would do; write nothing
    python code/tools/publish.py site            do it
    python code/tools/publish.py hub [--check]   the same for the hub
          [--root DIR]                           another book folder (the tests use the fixture book)

Stage 06 builds the site in build/site/ and the hub in build/hub/. This tool
copies one of them into the local checkout of its public repository
(book.yml, public.site.checkout or public.hub.checkout) and records the SHA-256 of every file it wrote in `.book-publish.json` there. The
record is committed with the files, so the next publish, from any machine,
knows which files are its own and what they held.

A FIX MADE IN THE PUBLIC REPOSITORY IS NEVER LOST. Readers report mistakes on
the public repository, and a maintainer may fix one there by hand. Before it
writes anything, this tool compares every file it wrote last time with the
record. When one was changed or deleted by hand, it stops, writes nothing, and
lists the files. Port each fix back to the sources (src/, site/, hub/, book.yml),
rebuild with code/run_all.py, and publish again: a file whose new build equals
the hand-edited copy goes through, because the fix has been ported.

IT NEVER TOUCHES A FILE IT DID NOT WRITE. A file in the checkout that the
record does not list (a workflow, a CNAME, a note) is left alone. When the new
build would overwrite such a file with different bytes, the tool stops and
names it. A file the record lists and the new build no longer has is removed,
as long as nobody edited it.

IT READS ONE FOLDER AND WRITES ONE. It copies <root>/build/site or build/hub, never a folder
named on the command line, into the checkout that book.yml names, which the
loader requires to lie outside the book. Neither may be a symbolic link.

IT ONLY COPIES. Committing, pushing and `quarto publish gh-pages` are separate
steps in the checkout, and the tool prints them. In this repository each one
asks before it runs (.claude/settings.json), and so does a publish without
--check.

Exit 0 when the publish is done or would be clean, 1 when it stopped, 2 on a
usage error.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "code"))
import book as B  # noqa: E402

USAGE = "usage: publish.py site|hub [--check] [--root DIR]"
RECORD = ".book-publish.json"
TARGETS = ("site", "hub")
QUARTO_OWN = {"_site", ".quarto"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


RESERVED = {".git", RECORD, *QUARTO_OWN}


def safe(rel: str) -> bool:
    """A path the tool may write: plain parts inside the checkout, never git's own, Quarto's or the record.

    Every part is compared case-folded, because the default file system of a Mac
    and of Windows ignores case: .GIT/config there is .git/config.
    """
    parts = rel.split("/")
    return bool(rel) and "\\" not in rel and ":" not in rel and not rel.startswith("/") \
        and all(part not in ("", ".", "..") and part.casefold() not in {r.casefold() for r in RESERVED}
                for part in parts)


def inside(dst: Path, rel: str) -> bool:
    """Whether the path resolves inside the checkout and outside its .git folder."""
    path, top = (dst / rel).resolve(), dst.resolve()
    return top in path.parents and not (path == top / ".git" or (top / ".git") in path.parents)


def built(src: Path) -> dict[str, bytes]:
    """Every file of the build, by posix path, Quarto's render output aside."""
    files = {}
    for path in sorted(src.rglob("*")):
        rel = path.relative_to(src)
        if rel.parts[0] in QUARTO_OWN or not path.is_file():
            continue
        files[rel.as_posix()] = path.read_bytes()
    return files


def read_record(dst: Path) -> tuple[dict[str, str], list[str]]:
    """The files the last publish wrote, and any reason the record cannot be trusted."""
    path = dst / RECORD
    if not path.exists():
        return {}, []
    try:
        data = json.loads(path.read_text())
        files = data["files"]
        assert isinstance(files, dict)
    except (ValueError, KeyError, AssertionError, TypeError):
        return {}, [f"{RECORD} does not parse; restore it from git before publishing"]
    bad = [p for p, h in files.items() if not (isinstance(p, str) and safe(p) and isinstance(h, str))]
    if bad:
        return {}, [f"{RECORD} lists a path this tool would never write: {p!r}" for p in bad]
    return files, []


def through_link(dst: Path, rel: str) -> bool:
    """Whether a path in the checkout is, or passes through, a symbolic link."""
    path = dst
    for part in PurePosixPath(rel).parts:
        path = path / part
        if path.is_symlink():
            return True
    return False


def plan(src: Path, dst: Path) -> dict:
    """What a publish would do, and every reason it must not."""
    new = built(src)
    old, problems = read_record(dst)
    if problems:
        return {"problems": problems, "edited": [], "foreign": [], "write": [], "remove": [], "files": {},
                "record": False}
    problems += [f"the build holds a path this tool would never write: {rel!r}" for rel in new if not safe(rel)]
    if problems:
        return {"problems": problems, "edited": [], "foreign": [], "write": [], "remove": [], "files": {},
                "record": False}
    edited, foreign, write, remove = [], [], [], []
    for rel in sorted(set(new) | set(old)):
        if through_link(dst, rel):
            problems.append(f"{rel} is or passes through a symbolic link in the checkout")
            continue
        if not inside(dst, rel):
            problems.append(f"{rel} resolves outside the checkout or into its .git folder")
            continue
        here = dst / rel
        current = here.read_bytes() if here.is_file() else None
        if rel in old:
            touched = current is None or sha(current) != old[rel]
            if touched and (rel not in new and current is not None or rel in new and current != new[rel]):
                edited.append(f"{rel} ({'deleted' if current is None else 'changed'} by hand)")
                continue
        elif current is not None and rel in new and current != new[rel]:
            foreign.append(rel)
            continue
        if rel in new and current != new[rel]:
            write.append(rel)
        elif rel not in new and current is not None:
            remove.append(rel)
    files = {rel: sha(data) for rel, data in new.items()}
    return {"problems": problems, "edited": edited, "foreign": foreign, "write": write,
            "remove": remove, "files": files, "new": new, "record": files != old}


def source_commit(root: Path) -> str:
    res = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True)
    if res.returncode != 0:
        return "unknown"
    dirty = subprocess.run(["git", "-C", str(root), "status", "--porcelain"], capture_output=True, text=True)
    return res.stdout.strip() + ("-dirty" if dirty.stdout.strip() else "")


def apply(p: dict, dst: Path, root: Path) -> None:
    for rel in p["write"]:
        path = dst / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(p["new"][rel])
    for rel in p["remove"]:
        (dst / rel).unlink()
        parent = (dst / rel).parent
        while parent != dst and parent.is_dir() and not any(parent.iterdir()):
            parent.rmdir()
            parent = parent.parent
    record = {"tool": "code/tools/publish.py of the private authoring repository",
              "source_commit": source_commit(root),
              "files": dict(sorted(p["files"].items()))}
    (dst / RECORD).write_text(json.dumps(record, indent=1) + "\n")


def report(target: str, p: dict, dst: Path, check: bool) -> int:
    if p["problems"] or p["edited"] or p["foreign"]:
        print(f"publish {target}: STOPPED, nothing was written to {dst}")
        for line in p["problems"]:
            print(f"  - {line}")
        if p["edited"]:
            print("  Fixed by hand in the public repository since the last publish:")
            print("\n".join(f"    {e}" for e in p["edited"]))
            print("  Port each fix back to the sources (src/, site/, hub/, book.yml), rebuild with")
            print("  code/run_all.py, and publish again: a file whose build now matches goes through.")
        if p["foreign"]:
            print("  Not written by this tool, and the new build would overwrite them:")
            print("\n".join(f"    {f}" for f in p["foreign"]))
            print("  Move or delete each one in the public repository, or remove it from the build.")
        return 1
    if not p["write"] and not p["remove"]:
        if p["record"]:
            print(f"publish {target}: {dst} already holds this build; "
                  f"{'would update' if check else 'updated'} {RECORD} (a fix ported back, or a file adopted)")
        else:
            print(f"publish {target}: {dst} already holds this build; nothing to do")
        return 0
    verb = "would write" if check else "wrote"
    print(f"publish {target}: {verb} {len(p['write'])} file(s), "
          f"{'would remove' if check else 'removed'} {len(p['remove'])}, in {dst}")
    for rel in p["write"]:
        print(f"  + {rel}")
    for rel in p["remove"]:
        print(f"  - {rel}")
    if not check:
        print("Next, in the public checkout (each step asks first):")
        print(f"  git -C {dst} add -A && git -C {dst} commit -m 'Publish from the authoring repository'")
        print(f"  git -C {dst} push")
        print(f"  cd {dst} && quarto publish gh-pages --no-prompt --no-browser")
    return 0


def main(argv: list[str]) -> int:
    args = list(argv)
    if not args or args[0] not in TARGETS:
        print(USAGE, file=sys.stderr)
        return 2
    target, args = args[0], args[1:]
    check = "--check" in args
    args = [a for a in args if a != "--check"]
    root = ROOT
    if args[:1] == ["--root"] and len(args) == 2:
        root, args = Path(args[1]).resolve(), []
    if args:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        book = B.load(root / "book.yml", root=root)
    except B.BookError as exc:
        print(exc, file=sys.stderr)
        return 1
    src, dst = root / "build" / target, getattr(book, target).checkout
    for path in (root / "build", src, dst):
        if path.is_symlink():
            print(f"publish {target}: {path} is a symbolic link; refusing", file=sys.stderr)
            return 1
    if not src.is_dir():
        print(f"publish {target}: {src} does not exist; run code/run_all.py first", file=sys.stderr)
        return 1
    if not (dst / ".git").exists():
        print(f"publish {target}: {dst} is not a git checkout; clone {getattr(book, target).repo} "
              f"there first", file=sys.stderr)
        return 1
    p = plan(src, dst)
    clean = not (p["problems"] or p["edited"] or p["foreign"])
    if clean and not check and (p["write"] or p["remove"] or p["record"]):
        apply(p, dst, root)
    return report(target, p, dst, check)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
