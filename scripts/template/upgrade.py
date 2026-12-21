"""Upgrade a project made from this template to a newer version of its core.

    .venv/bin/python scripts/template/upgrade.py check --project ../project2026x
    .venv/bin/python scripts/template/upgrade.py apply --project ../project2026x
    .venv/bin/python scripts/template/upgrade.py diff  --project ../project2026x CLAUDE.md

Run it from the template's own checkout. It reads the template at one git ref,
by default the newest tag named v*, and never from the working tree, so an
upgrade is reproducible from its tag (issue #15, D-0028).

WHAT IT TOUCHES. `.template/manifest.toml`, read at that ref, sorts every file:
core files belong to the template, core-marked files hold a template-owned
block between two marker lines, and everything else belongs to the project. The
tool writes only core files and core blocks, and never a project file.

WHAT IT REFUSES TO OVERWRITE. A core file is replaced only when the project's
copy equals some version the template itself once had, found in the template's
git history, so it carries no local change. A core file the project changed is
a CONFLICT: the tool leaves it as it is and lists it, and `--take-template PATH`
takes the template's version for that one path after a person has read the
difference with `diff`. A core block is judged the same way. A project file
whose core block has no markers yet is adopted when it holds the line that
starts the block, and the text from that line on matches an earlier template.

WHAT A PROJECT KEEPS FOR ITSELF. A project lists in `.template/local.toml`, as
`own = ["path or pattern", ...]`, the shared paths it has decided to own, such as
a workflow that does not fit its layout. The tool then never adds, updates or
removes them, and lists them so the decision stays visible.

    check   read-only; prints the plan as Markdown. Exit 0 when the project is
            current, 1 when there is work or a conflict, 2 when refused.
    apply   writes the plan into a clean project on a branch that is not main,
            and records the version in .template/installed.json. It commits
            nothing, so the change goes through review as a pull request.
            Exit 0 when nothing is left in conflict, 1 when some is, 2 when refused.
    diff    prints the difference between the project's copy and the template's.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

TEMPLATE_ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ".template/manifest.toml"
INSTALLED = ".template/installed.json"
LOCAL = ".template/local.toml"
BEGIN, END = "TEMPLATE-CORE:BEGIN", "TEMPLATE-CORE:END"
KINDS = ("template_only", "core_marked", "core", "advise")
PROTECTED_BRANCHES = {"main", "master"}
FILE_MODES = {"100644", "100755"}
VERSION = re.compile(r"\d+\.\d+\.\d+")


class Refused(Exception):
    """A precondition failed; nothing was written."""


def git(repo: Path, *args: str) -> bytes:
    out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=False)
    if out.returncode != 0:
        detail = out.stderr.decode(errors="replace").strip()
        raise Refused(f"git {' '.join(args)} failed in {repo}: {detail}")
    return out.stdout


def blob_id(data: bytes) -> str:
    """The id git gives this content. It identifies a version and protects
    nothing, so SHA-1 is right here: it is what the template history records."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def check_rel(rel: str) -> PurePosixPath:
    """A relative path that stays inside a repository and outside .git."""
    p = PurePosixPath(rel)
    if not rel or p.is_absolute() or rel != p.as_posix() or any(
            part in ("..", ".", ".git") for part in p.parts):
        raise Refused(f"unsafe path: {rel!r}")
    return p


# --- the template ------------------------------------------------------------

@dataclass
class Template:
    root: Path
    ref: str
    commit: str
    version: str
    rules: dict[str, list[str]]
    tree: dict[str, tuple[str, str]]      # path -> (mode, blob) at the ref
    known: dict[str, set[str]]            # path -> every blob it had up to the ref

    def read(self, blob: str) -> bytes:
        return git(self.root, "cat-file", "blob", blob)

    def kind(self, path: str) -> str:
        p = PurePosixPath(path)
        for kind in KINDS:
            if any(p.full_match(pattern) for pattern in self.rules[kind]):
                return kind
        return "project"


def newest_tag(root: Path) -> str:
    tags = git(root, "tag", "--list", "v*", "--sort=-v:refname").decode().split()
    if not tags:
        raise Refused("the template has no tag named v*; pass --ref")
    return tags[0]


def parse_manifest(text: str) -> tuple[str, dict[str, list[str]]]:
    data = tomllib.loads(text)
    extra = set(data) - set(KINDS) - {"version"}
    if extra:
        raise Refused(f"{MANIFEST}: unknown keys {sorted(extra)}")
    version = data.get("version")
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise Refused(f"{MANIFEST}: version must look like 3.0.0, not {version!r}")
    rules = {}
    for kind in KINDS:
        patterns = data.get(kind, [])
        if not isinstance(patterns, list) or not all(isinstance(x, str) for x in patterns):
            raise Refused(f"{MANIFEST}: {kind} must be a list of paths")
        for pattern in patterns:
            check_rel(pattern)
        rules[kind] = patterns
    return version, rules


def load_template(root: Path, ref: str | None) -> Template:
    ref = ref or newest_tag(root)
    commit = git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").decode().strip()
    version, rules = parse_manifest(git(root, "show", f"{commit}:{MANIFEST}").decode())
    tree: dict[str, tuple[str, str]] = {}
    for line in git(root, "ls-tree", "-r", "--full-tree", commit).decode().splitlines():
        meta, path = line.split("\t", 1)
        mode, _type, blob = meta.split()
        tree[check_rel(path).as_posix()] = (mode, blob)
    known: dict[str, set[str]] = {}
    raw = git(root, "log", "-m", "--root", "--raw", "--no-abbrev", "--no-renames",
              "--format=", commit).decode()
    for line in raw.splitlines():
        if not line.startswith(":"):
            continue
        meta, path = line[1:].split("\t", 1)
        _old_mode, _new_mode, old, new, status = meta.split()
        if path.startswith('"'):
            raise Refused(f"the template history has a path git had to quote: {path}")
        for blob in (old, new):
            if set(blob) != {"0"}:
                known.setdefault(path, set()).add(blob)
    for path, (_mode, blob) in tree.items():
        known.setdefault(path, set()).add(blob)
    return Template(root, ref, commit, version, rules, tree, known)


# --- core blocks ---------------------------------------------------------------

def split_marked(text: str) -> tuple[str, str, str] | None:
    """(before, block, after), the block being the marker lines and what is
    between them; None unless there is exactly one BEGIN followed by one END."""
    lines = text.splitlines(keepends=True)
    begins = [i for i, line in enumerate(lines) if BEGIN in line]
    ends = [i for i, line in enumerate(lines) if END in line and BEGIN not in line]
    if len(begins) != 1 or len(ends) != 1 or ends[0] < begins[0]:
        return None
    b, e = begins[0], ends[0]
    return "".join(lines[:b]), "".join(lines[b:e + 1]), "".join(lines[e + 1:])


def inner(block: str) -> str:
    """The text of a block without its two marker lines."""
    return "".join(block.splitlines(keepends=True)[1:-1]).rstrip("\n")


def anchor_of(block: str) -> str:
    """The first non-empty line inside a block: where the shared part starts."""
    for line in block.splitlines()[1:-1]:
        if line.strip():
            return line.rstrip()
    raise Refused("a core block of the template is empty")


def project_split(text: str, anchor: str) -> tuple[str, str, str, bool] | None:
    """(before, old shared text, after, had markers) for a project's copy, or None.

    Without markers, the shared part is taken to start at the anchor line and
    run to the end of the file, which is where the template put it before the
    markers existed."""
    parts = split_marked(text)
    if parts:
        before, block, after = parts
        return before, inner(block), after, True
    lines = text.splitlines(keepends=True)
    hits = [i for i, line in enumerate(lines) if line.rstrip() == anchor]
    if len(hits) != 1:
        return None
    i = hits[0]
    return "".join(lines[:i]), "".join(lines[i:]).rstrip("\n"), "", False


def known_shared(t: Template, path: str, anchor: str) -> set[str]:
    """The shared text of every version of a core-marked file in the history."""
    seen = set()
    for blob in t.known.get(path, ()):
        parts = project_split(t.read(blob).decode(errors="replace"), anchor)
        if parts:
            seen.add(parts[1])
    return seen


# --- the plan ----------------------------------------------------------------

@dataclass
class Entry:
    path: str
    kind: str
    action: str     # add, update, adopt, current, conflict, obsolete, obsolete-kept, advise, owned, unsupported
    note: str = ""
    data: bytes | None = None
    mode: str = "100644"


def project_path(project: Path, rel: str) -> tuple[Path, str | None]:
    """The file in the project, and why it cannot be used, if it cannot."""
    current = project
    for part in check_rel(rel).parts:
        current = current / part
        if current.is_symlink():
            return current, f"{current.relative_to(project).as_posix()} is a symbolic link"
    if current.exists() and not current.is_file():
        return current, "it is not a regular file"
    return current, None


def project_owns(project: Path) -> list[str]:
    """The patterns of shared paths this project keeps for itself, from its
    .template/local.toml: for example a workflow that does not fit its layout."""
    f, problem = project_path(project, LOCAL)
    if problem:
        raise Refused(f"{LOCAL}: {problem}")
    if not f.is_file():
        return []
    try:
        data = tomllib.loads(f.read_text())
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise Refused(f"{LOCAL}: {exc}") from exc
    if set(data) - {"own"}:
        raise Refused(f"{LOCAL}: unknown keys {sorted(set(data) - {'own'})}; only 'own' is read")
    own = data.get("own", [])
    if not isinstance(own, list) or not all(isinstance(x, str) for x in own):
        raise Refused(f"{LOCAL}: own must be a list of paths")
    for pattern in own:
        check_rel(pattern)
    return own


def plan(t: Template, project: Path, take: set[str] = frozenset()) -> list[Entry]:
    entries: list[Entry] = []
    own = project_owns(project)
    for path, (mode, blob) in sorted(t.tree.items()):
        kind = t.kind(path)
        if kind in ("project", "template_only"):
            continue
        if any(PurePosixPath(path).full_match(pattern) for pattern in own):
            entries.append(Entry(path, kind, "owned", f"listed in {LOCAL}"))
            continue
        if mode not in FILE_MODES:
            entries.append(Entry(path, kind, "unsupported", f"git mode {mode}"))
            continue
        target = t.read(blob)
        f, problem = project_path(project, path)
        if problem:
            entries.append(Entry(path, kind, "conflict", problem))
            continue
        exists = f.is_file()
        if kind == "advise":
            if not exists:
                entries.append(Entry(path, kind, "advise", "the template has it and this project does not"))
            elif blob_id(f.read_bytes()) != blob:
                entries.append(Entry(path, kind, "advise", "the template's version differs"))
            continue
        if not exists:
            entries.append(Entry(path, kind, "add", data=target, mode=mode))
            continue
        here = f.read_bytes()
        exec_here = os.access(f, os.X_OK)
        mode_differs = exec_here != (mode == "100755")
        if kind == "core":
            if blob_id(here) == blob:
                action = "update" if mode_differs else "current"
                entries.append(Entry(path, kind, action, "the executable bit" if mode_differs else "",
                                     data=target, mode=mode))
            elif blob_id(here) in t.known.get(path, ()):
                entries.append(Entry(path, kind, "update", data=target, mode=mode))
            elif path in take:
                entries.append(Entry(path, kind, "update", "local changes replaced, as asked",
                                     data=target, mode=mode))
            else:
                entries.append(Entry(path, kind, "conflict", "changed in this project"))
            continue
        # core_marked
        parts = split_marked(target.decode())
        if parts is None:
            raise Refused(f"{path} at {t.ref} lacks one {BEGIN} / {END} pair")
        _, block, _ = parts
        anchor = anchor_of(block)
        try:
            mine = project_split(here.decode(), anchor)
        except UnicodeDecodeError:
            entries.append(Entry(path, kind, "conflict", "it is not UTF-8 text"))
            continue
        if mine is None:
            if path in take:
                entries.append(Entry(path, kind, "update", "whole file replaced, as asked",
                                     data=target, mode=mode))
            else:
                entries.append(Entry(path, kind, "conflict",
                                     f"no {BEGIN} marker, and the line {anchor!r} that starts "
                                     "the shared part is not there exactly once"))
            continue
        before, shared, after, had_markers = mine
        new = (before + block + after).encode()
        action = "update" if had_markers else "adopt"
        if new == here:
            entries.append(Entry(path, kind, "current"))
        elif shared == inner(block) or shared in known_shared(t, path, anchor):
            entries.append(Entry(path, kind, action, data=new, mode=mode))
        elif path in take:
            entries.append(Entry(path, kind, action, "local changes to the shared part replaced, as asked",
                                 data=new, mode=mode))
        else:
            entries.append(Entry(path, kind, "conflict", "the shared part was changed in this project"))
    for path in sorted(t.known):
        if path in t.tree or t.kind(path) not in ("core", "core_marked"):
            continue
        if any(PurePosixPath(path).full_match(pattern) for pattern in own):
            continue
        f, problem = project_path(project, path)
        if problem or not f.is_file():
            continue
        if blob_id(f.read_bytes()) in t.known[path]:
            entries.append(Entry(path, t.kind(path), "obsolete", "the template no longer has it"))
        else:
            entries.append(Entry(path, t.kind(path), "obsolete-kept",
                                 "the template no longer has it, and this project changed it"))
    unknown = sorted(take - {e.path for e in entries})
    if unknown:
        raise Refused(f"--take-template names paths with nothing to take: {', '.join(unknown)}")
    return entries


# --- apply -------------------------------------------------------------------

def preconditions(t: Template, project: Path) -> str:
    """The project's branch, once the project is safe to write; else Refused."""
    top = Path(git(project, "rev-parse", "--show-toplevel").decode().strip()).resolve()
    if top != project.resolve():
        raise Refused(f"{project} is not the top of a git repository")
    if top == t.root.resolve():
        raise Refused("the template does not upgrade itself")
    if git(project, "status", "--porcelain").strip():
        raise Refused("the project has uncommitted changes; commit or stash them first")
    branch = git(project, "branch", "--show-current").decode().strip()
    if not branch or branch in PROTECTED_BRANCHES:
        raise Refused(f"switch the project to a new branch first, for example: "
                      f"git switch -c template-upgrade-v{t.version}")
    return branch


def apply(t: Template, project: Path, entries: list[Entry]) -> None:
    for e in entries:
        if e.action not in ("add", "update", "adopt", "obsolete"):
            continue
        f, problem = project_path(project, e.path)
        if problem:
            raise Refused(f"{e.path}: {problem}")
        if e.action in ("add", "update", "adopt"):
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(e.data)
            f.chmod(0o755 if e.mode == "100755" else 0o644)
        elif e.action == "obsolete":
            f.unlink()
    record = {"version": t.version, "ref": t.ref, "commit": t.commit}
    f, problem = project_path(project, INSTALLED)
    if problem:
        raise Refused(f"{INSTALLED}: {problem}")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")


# --- the report ----------------------------------------------------------------

SECTIONS = [
    ("conflict", "Conflicts: shared files this project changed, left as they are",
     "Read each difference with `upgrade.py diff --project . PATH`. Keep the project's version, "
     "or take the template's with `--take-template PATH`."),
    ("obsolete-kept", "Shared files the template dropped, changed here and kept", ""),
    ("unsupported", "Files the tool cannot install", ""),
    ("add", "Added", ""),
    ("update", "Updated", ""),
    ("adopt", "Core block adopted (markers added, the project's own part kept)", ""),
    ("obsolete", "Removed: shared files the template dropped, unchanged here", ""),
    ("advise", "Project files where the template has another version (compare by hand)",
     "The tool never writes these; `upgrade.py diff --project . PATH` shows the difference."),
    ("owned", f"Shared files this project keeps for itself ({LOCAL})", ""),
]


def report(t: Template, project: Path, entries: list[Entry], applied: bool) -> str:
    counts = {action: sum(e.action == action for e in entries) for action, _, _ in SECTIONS}
    current = sum(e.action == "current" for e in entries)
    verb = "applied" if applied else "planned"
    out = [f"## Template upgrade to v{t.version} ({verb})", "",
           f"Template `{t.ref}` at commit `{t.commit[:12]}`; project `{project.name}`.", "",
           "| What | Files |", "|---|---|"]
    out += [f"| {title.split(':')[0].split(' (')[0]} | {counts[action]} |"
            for action, title, _ in SECTIONS if counts[action]]
    out += [f"| Already current | {current} |", ""]
    for action, title, hint in SECTIONS:
        rows = [e for e in entries if e.action == action]
        if not rows:
            continue
        out += [f"### {title}", ""]
        if hint:
            out += [hint, ""]
        out += [f"- `{e.path}`" + (f": {e.note}" if e.note else "") for e in rows]
        out.append("")
    if not any(n for action, n in counts.items() if action not in ("advise", "owned")):
        out += ["Nothing to do: every shared file is current.", ""]
    return "\n".join(out)


def show_diff(t: Template, project: Path, path: str) -> str:
    rel = check_rel(path).as_posix()
    if rel not in t.tree:
        raise Refused(f"the template has no {rel} at {t.ref}")
    theirs = t.read(t.tree[rel][1]).decode(errors="replace")
    f, problem = project_path(project, rel)
    if problem:
        raise Refused(f"{rel}: {problem}")
    mine = f.read_text(errors="replace") if f.is_file() else ""
    label = ""
    # A file shared by halves: compare only the shared block, since the rest
    # belongs to the project and differs on purpose (issue #42). A project copy
    # without the block's anchor is shown whole, as the plan reports it.
    parts = split_marked(theirs) if t.kind(rel) == "core_marked" else None
    ours = project_split(mine, anchor_of(parts[1])) if parts and mine else None
    if ours:
        theirs, mine, label = inner(parts[1]) + "\n", ours[1] + "\n", " (shared block)"
    return "".join(difflib.unified_diff(mine.splitlines(keepends=True), theirs.splitlines(keepends=True),
                                        f"project/{rel}{label}", f"template {t.ref}/{rel}{label}"))


# --- command line --------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("command", choices=("check", "apply", "diff"))
    ap.add_argument("paths", nargs="*", help="for diff: the paths to compare")
    ap.add_argument("--project", required=True, type=Path, help="the project's folder")
    ap.add_argument("--template", type=Path, default=TEMPLATE_ROOT,
                    help="the template's git checkout (default: the one holding this script)")
    ap.add_argument("--ref", help="the template version to install (default: the newest v* tag)")
    ap.add_argument("--take-template", action="append", default=[], metavar="PATH",
                    help="take the template's version of this conflicted path (repeatable)")
    ap.add_argument("--report", type=Path, help="also write the report to this file")
    args = ap.parse_args(argv)
    try:
        project = args.project.resolve()
        if not project.is_dir():
            raise Refused(f"no folder {args.project}")
        t = load_template(args.template.resolve(), args.ref)
        if args.command == "diff":
            if not args.paths:
                raise Refused("diff needs at least one path")
            for path in args.paths:
                sys.stdout.write(show_diff(t, project, path) or f"{path}: no difference\n")
            return 0
        if args.paths:
            raise Refused(f"{args.command} takes no paths; use --take-template PATH")
        take = {check_rel(p).as_posix() for p in args.take_template}
        if args.command == "apply":
            preconditions(t, project)
        entries = plan(t, project, take)
        if args.command == "apply":
            apply(t, project, entries)
        text = report(t, project, entries, applied=args.command == "apply")
    except Refused as exc:
        print(f"upgrade: refused: {exc}", file=sys.stderr)
        return 2
    print(text)
    if args.report:
        args.report.write_text(text + "\n")
    conflicts = any(e.action in ("conflict", "unsupported") for e in entries)
    if args.command == "check":
        return 1 if conflicts or any(e.action not in ("current", "advise", "owned") for e in entries) else 0
    return 1 if conflicts else 0


if __name__ == "__main__":
    sys.exit(main())
