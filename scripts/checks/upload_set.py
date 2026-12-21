"""List, or copy, the files an editorial system receives with the paper.

    python scripts/checks/upload_set.py                     list the upload set
    python scripts/checks/upload_set.py --copy-to _upload   copy it into a folder

The upload set is the flattened `submission/manuscript.tex`, the class and
style files it compiles with, and every figure it includes. The figures are
read from the manuscript rather than named anywhere else, so the
`submission-check` job in `.github/workflows/build-manuscript.yml` fits any
paper the template carries (issue #46).

A figure the manuscript includes but `submission/` lacks is an error, and so is
a manuscript that is absent. A missing file must fail here, in CI, because the
compile that follows would otherwise prove less than it claims, and an editor
would be the one to notice.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUBMISSION = ROOT / "submission"
MANUSCRIPT = "manuscript.tex"
SUPPORT = ("elsarticle.cls", "elsarticle-harv.bst")
INCLUDE = re.compile(r"\\includegraphics\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}")
GRAPHIC_SUFFIXES = (".pdf", ".png", ".jpg", ".jpeg", ".eps")


def strip_comments(text: str) -> str:
    """Drop each line from its first unescaped percent sign."""
    return "\n".join(re.split(r"(?<!\\)%", line, maxsplit=1)[0] for line in text.splitlines())


def figures(tex: str) -> list[str]:
    """The figure files a manuscript includes, in order, each named once."""
    seen: list[str] = []
    for name in INCLUDE.findall(strip_comments(tex)):
        name = name.strip()
        if not name.lower().endswith(GRAPHIC_SUFFIXES):
            name += ".pdf"
        if name not in seen:
            seen.append(name)
    return seen


def upload_set(folder: Path) -> tuple[list[Path], list[str]]:
    """The files to upload, and the problems that stop the upload."""
    manuscript = folder / MANUSCRIPT
    if not manuscript.exists():
        return [], [f"{manuscript} does not exist; run scripts/submission/build_submission.py"]
    names = [MANUSCRIPT, *SUPPORT, *figures(manuscript.read_text())]
    problems = []
    for name in names:
        if "/" in name:
            problems.append(f"{name}: the flattened manuscript must name a bare file")
        elif not (folder / name).is_file():
            problems.append(f"{name} is named by {MANUSCRIPT} but missing from {folder.name}/")
    return [folder / n for n in names], problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--copy-to", type=Path, default=None,
                    help="copy the upload set into this folder, creating it")
    ap.add_argument("--folder", type=Path, default=SUBMISSION, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    files, problems = upload_set(args.folder)
    for problem in problems:
        print(f"upload_set: {problem}", file=sys.stderr)
    if problems:
        return 1
    if args.copy_to is not None:
        args.copy_to.mkdir(parents=True, exist_ok=True)
        for path in files:
            shutil.copy2(path, args.copy_to / path.name)
    for path in files:
        print(path.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
