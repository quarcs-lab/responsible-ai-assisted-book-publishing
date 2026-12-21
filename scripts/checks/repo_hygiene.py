"""Refuse the files that must never enter git, before they enter it.

    python scripts/checks/repo_hygiene.py            every file in HEAD (CI)
    python scripts/checks/repo_hygiene.py --staged   what a commit is about to add
                                                     (the git pre-commit hook)

Four rules, each a mistake that is cheap to make and expensive to undo once a
commit has been pushed, because removing a file from history means rewriting
it, and this repository forbids that (CLAUDE.md section 12):

  1. SIZE. No file over 50 MB. GitHub rejects 100 MB outright and warns at 50,
     and a large input belongs in the data store of issue #13, not in git.
  2. SECRETS BY NAME. No file whose name says it holds a credential: .env,
     *.pem, *.key, *.p12, *.pfx, id_rsa and friends, .netrc, .git-credentials,
     credentials.*, service-account JSON. The content scan is gitleaks, in the
     `secrets` CI workflow; this rule catches the file before its content is
     ever read.
  3. EMBEDDED REPOSITORIES. No gitlink (a nested repository added by accident)
     that .gitmodules does not declare. A folder copied in from another clone
     carries its own .git, and `git add` records it as an empty pointer.
  4. NEW RAW DATA, ONLY ON PURPOSE (--staged only). A commit that adds a file
     under data/raw/ is refused unless ALLOW_RAW_DATA=1 is set for that one
     commit. Raw data is immutable truth, so adding some is a decision that
     deserves a deliberate keystroke and a line in data/raw/README.md.

The script uses the standard library only and runs on any python3, so the hook
works before .venv/ exists. Issue #5.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

LIMIT_BYTES = 50 * 1024 * 1024
RAW_PREFIX = "data/raw/"

SECRET_PATTERNS = [
    r"(^|/)\.env(\.[^/]*)?$",
    r"\.pem$",
    r"\.key$",
    r"\.p12$",
    r"\.pfx$",
    r"(^|/)id_(rsa|dsa|ecdsa|ed25519)(\.pub)?$",
    r"(^|/)\.netrc$",
    r"(^|/)\.git-credentials$",
    r"(^|/)credentials\.[^/]+$",
    r"(^|/)[^/]*service[-_]?account[^/]*\.json$",
]
# Templates that document a secret without holding one.
SECRET_ALLOW = [r"(^|/)\.env\.(example|sample|template)$"]


def is_secret_name(path: str) -> bool:
    low = path.lower()
    if any(re.search(p, low) for p in SECRET_ALLOW):
        return False
    return any(re.search(p, low) for p in SECRET_PATTERNS)


def check(entries, *, staged: bool, allow_raw: bool, submodules: set[str]) -> list[str]:
    """Return one message per violation.

    `entries` is an iterable of (path, size_in_bytes, mode, is_new), where mode
    is the git file mode as a string ("160000" marks a gitlink).
    """
    problems = []
    for path, size, mode, is_new in entries:
        if mode == "160000":
            if path not in submodules:
                problems.append(f"{path}: an embedded repository (gitlink) that "
                                ".gitmodules does not declare; remove it with "
                                "`git rm --cached` and keep the folder out of git")
            continue
        if size > LIMIT_BYTES:
            problems.append(f"{path}: {size / 1e6:.1f} MB is over the 50 MB limit; "
                            "large inputs belong in the data store (issue #13)")
        if is_secret_name(path):
            problems.append(f"{path}: the name says it holds a credential; "
                            "never commit it (add it to .gitignore)")
        if staged and is_new and path.startswith(RAW_PREFIX) and not allow_raw \
                and not path.endswith("README.md"):
            problems.append(f"{path}: a new file under data/raw/. If this is "
                            "deliberate, document it in data/raw/README.md and "
                            "commit again with ALLOW_RAW_DATA=1")
    return problems


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True,
                          check=True).stdout


def submodule_paths() -> set[str]:
    if not os.path.exists(".gitmodules"):
        return set()
    out = subprocess.run(["git", "config", "-f", ".gitmodules", "--get-regexp",
                          r"submodule\..*\.path"], capture_output=True, text=True).stdout
    return {line.split(" ", 1)[1].strip() for line in out.splitlines() if " " in line}


def staged_entries():
    """(path, size, mode, is_new) for every file the index adds or changes.

    --no-renames matters: with rename detection on (git's default), a file
    renamed to `.env` would be listed as R and could slip past a filter; with
    it off, the new path is an ordinary A. Every record is then exactly two
    fields, so the pairing below cannot drift out of step.
    """
    out = git("diff", "--cached", "--name-status", "--no-renames",
              "--diff-filter=ACMT", "-z")
    fields = out.split("\0")
    pairs = list(zip(fields[0::2], fields[1::2]))
    for status, path in pairs:
        if not path:
            continue
        info = git("ls-files", "-s", "--", path).split()
        mode, sha = (info[0], info[1]) if info else ("100644", "")
        size = 0 if mode == "160000" or not sha else int(git("cat-file", "-s", sha).strip())
        yield path, size, mode, status == "A"


def head_entries():
    """(path, size, mode, False) for every file committed in HEAD."""
    out = git("ls-tree", "-r", "-l", "-z", "HEAD")
    for rec in out.split("\0"):
        if not rec:
            continue
        meta, path = rec.split("\t", 1)
        mode, _type, _sha, size = meta.split()
        yield path, 0 if size == "-" else int(size), mode, False


def main(argv: list[str]) -> int:
    staged = "--staged" in argv
    root = git("rev-parse", "--show-toplevel").strip()
    os.chdir(root)
    entries = list(staged_entries() if staged else head_entries())
    problems = check(entries, staged=staged,
                     allow_raw=os.environ.get("ALLOW_RAW_DATA") == "1",
                     submodules=submodule_paths())
    scope = "staged files" if staged else "files in HEAD"
    for p in problems:
        print(f"repo hygiene: {p}", file=sys.stderr)
    print(f"repo hygiene: {len(entries)} {scope} checked, {len(problems)} problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
