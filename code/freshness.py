"""The freshness record of a notebook: the hashes of everything it was executed from.

The website and Colab show the outputs saved in notebooks/<slug>.ipynb, and
nobody re-executes a notebook to read it, so a saved output can only be trusted
if it was produced from the files the repository holds now. Stage 03 writes a
record into the notebook metadata (`book.freshness`):

    source   SHA-256 of src/<slug>.qmd
    values   SHA-256 of the book.yml values the source's tokens were filled with
    data     SHA-256 of every file under data/<nn>/, except its README files
    lock     SHA-256 of requirements-notebook.txt, the Colab-pinned packages
    tools    SHA-256 of the pipeline code that shapes a notebook

and `stale()` compares the record with the files as they are now, naming each
part that moved. Stage 04 runs it after every execution, and the freshness gate
runs it in CI, which never executes a notebook: CI checks that what an author
executed still matches what the repository holds, and nothing more.

No key of the record names a credential (token, key, secret, ...). The record
is committed in every notebook, and the secret scanner of CI reads such a key
holding a hash as a leaked secret.

A README under data/<nn>/ documents the data and cannot change an output, so
editing it does not make the notebook stale.

The lock and the tools are read from this repository even when --root points
at another book folder, because they are what executes the notebook.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import chapters as CH

REPO = Path(__file__).resolve().parents[1]
LOCK = Path("requirements-notebook.txt")
TOOLS = ("code/chapters.py", "code/notebook.py", "code/freshness.py",
         "code/02_notebooks.py", "code/03_execute.py")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def tools_hash(repo: Path = REPO) -> str:
    h = hashlib.sha256()
    for rel in TOOLS:
        h.update(rel.encode() + b"\0" + (repo / rel).read_bytes() + b"\0")
    return h.hexdigest()


def built_from(root: Path, book, slug: str) -> dict:
    """What stage 02 builds from: the source and the token values."""
    return {"source": sha(CH.source(root, slug)),
            "values": sha_text(json.dumps(CH.tokens(book, slug), sort_keys=True))}


def data_hashes(root: Path, slug: str) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): sha(p) for p in CH.data_files(root, slug)
            if not p.name.lower().startswith("readme")}


def record(root: Path, book, slug: str, repo: Path = REPO) -> dict:
    return {**built_from(root, book, slug), "data": data_hashes(root, slug),
            "lock": sha(repo / LOCK), "tools": tools_hash(repo)}


def stale(root: Path, book, slug: str, nb, repo: Path = REPO) -> list[str]:
    """The reasons the notebook no longer matches its files; empty when fresh."""
    old = nb.get("metadata", {}).get("book", {}).get("freshness")
    if not old:
        return ["it has no freshness record, so it was not executed by 03_execute.py"]
    new = record(root, book, slug, repo)
    reasons = []
    if old.get("source") != new["source"]:
        reasons.append(f"src/{slug}.qmd changed")
    if old.get("values") != new["values"]:
        reasons.append("the book.yml values its tokens use changed")
    before, now = old.get("data", {}), new["data"]
    for rel in sorted(set(before) | set(now)):
        if rel not in now:
            reasons.append(f"{rel} was removed")
        elif rel not in before:
            reasons.append(f"{rel} is new")
        elif before[rel] != now[rel]:
            reasons.append(f"{rel} changed")
    if old.get("lock") != new["lock"]:
        reasons.append(f"{LOCK} changed (other notebook packages)")
    if old.get("tools") != new["tools"]:
        reasons.append("the pipeline code that shapes notebooks changed")
    return reasons
