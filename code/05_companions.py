"""Stage 05: build the companions of the book in build/companions/.

    python code/05_companions.py [--root DIR]

A companion is a page that goes beside a chapter on the public site. This stage
builds every one of them from the private sources in companions/, and stage 06
copies the tree into the site under the same paths:

    quizzes/chNN.html   the quiz of chapter NN: one self-contained page, made by
                        code/quiz.py from companions/quizzes/banks/chNN.json and
                        the engine code/assets/quiz-engine.html (issue #27)

Every bank is checked before any page is written (quiz.problems: the schema,
its chapter in book.yml, the chapter title and the book title). One problem in
one bank stops the stage, so no page is ever built from a bank the merge gate
would refuse. The fact-checks are not run here: they are the work of the merge
gate (scripts/checks/quizzes.py), which runs them on every pull request.

The stage writes into <root>/build/companions and nowhere else, and a file it
did not write there is removed, so a deleted bank takes its page with it. It
refuses a build/ or build/companions that is a symbolic link. A book with no
bank gets an empty folder, which stage 06 reads as "no companions".
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import book as B  # noqa: E402
import chapters as CH  # noqa: E402
import quiz  # noqa: E402

USAGE = "usage: 05_companions.py [--root DIR]"


def tree(root: Path, book: B.Book) -> tuple[dict[str, bytes], list[str]]:
    """(every companion file by its path in the site, every problem found). Pages are built only
    when no bank has a problem."""
    problems: list[str] = []
    found: list[tuple[str, dict]] = []
    for path in quiz.banks(root):
        try:
            bank = quiz.load(path)
        except ValueError as exc:
            problems.append(str(exc))
            continue
        problems += [f"{path.name}: {p}" for p in quiz.problems(root, book, path, bank)]
        found.append((path.stem, bank))
    if problems:
        return {}, problems
    files = {quiz.page_name(nn): quiz.page(book, quiz.chapter_slug(book, nn), bank).encode("utf-8")
             for nn, bank in found}
    return files, []


def target(root: Path) -> Path:
    """<root>/build/companions, refused when it or build/ is a link."""
    build = root / "build"
    out = build / "companions"
    for path in (build, out):
        if path.is_symlink():
            raise SystemExit(f"05_companions: {path} is a symbolic link; build/ must be a plain folder "
                             "of this book, because the stage deletes what it did not write there")
    return out


def write(out: Path, files: dict[str, bytes]) -> tuple[int, int]:
    """Make `out` hold exactly `files`; (written, removed)."""
    out.mkdir(parents=True, exist_ok=True)
    removed = 0
    for path in sorted(out.rglob("*"), reverse=True):
        rel = path.relative_to(out).as_posix()
        if path.is_symlink() or path.is_file():
            if rel not in files:
                path.unlink()
                removed += 1
        elif path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    written = 0
    for rel, data in sorted(files.items()):
        path = out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_symlink():
            path.unlink()
        if not path.is_file() or path.read_bytes() != data:
            path.write_bytes(data)
            written += 1
    return written, removed


def main(argv: list[str]) -> int:
    root, extra = CH.cli(argv, USAGE)
    if extra:
        sys.exit(USAGE)
    out = target(root)
    try:
        book = B.load(root / "book.yml", root=root)
    except B.BookError as exc:
        print(exc, file=sys.stderr)
        return 1
    files, problems = tree(root, book)
    if problems:
        print(f"05_companions: {len(problems)} problem(s) in the quiz banks; no page was written:",
              file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1
    written, removed = write(out, files)
    print(f"05_companions: {len(files)} file(s) in {out}, {written} written, {removed} removed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
