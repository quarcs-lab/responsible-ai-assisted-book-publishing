"""Stage 05: build the companions of the book in build/companions/.

    python code/05_companions.py [--root DIR]

A companion is a page that goes beside a chapter on the public site. This stage
builds every one of them from the private sources in companions/, and stage 06
copies the tree into the site under the same paths:

    quizzes/chNN.html   the quiz of chapter NN: one self-contained page, made by
                        code/quiz.py from companions/quizzes/banks/chNN.json and
                        the engine code/assets/quiz-engine.html (issue #27)
    slides/chNN/        the lecture deck of chapter NN: index.html, slides_files/,
                        plots/ and figures/, rendered by Quarto from
                        companions/slides/chNN/slides.qmd, the live figures of
                        notebooks/<slug>.ipynb, the mind map of the chapter and the
                        shared theme in code/assets/slides/ (code/slides.py, issue #29)
    apps/chNN-data-apps.html, apps/chNN-model-apps.html (and their _files/)
                        the Data Apps and Model Apps pages of chapter NN: the saved
                        charts of notebooks/<slug>.ipynb with the titles, hints,
                        equations and takeaways of companions/apps/data_apps/chNN.json
                        and model_apps/chNN.json, rendered by Quarto on their own with
                        the format of the site (code/apps.py, issue #31)

Every bank, deck and app configuration is checked before anything is written
(quiz.problems: the schema, its chapter in book.yml, the chapter title and the
book title; slides.problems: its chapter, its notebook, its plots and its mind
map; apps.problems: its chapter, its notebook, its fields, and one chart for
each entry). One problem stops the stage, so nothing is ever built from a source
the merge gate would refuse. The fact-checks are not run here: they are the work of the merge
gate (scripts/checks/quizzes.py), which runs them on every pull request.

A deck or an app page is rendered with `quarto render`, a pure Pandoc render with
no kernel and no code, so the stage needs Quarto on PATH when the book has a deck
or an app page, and only then. CI's build job installs the pinned Quarto before it runs this stage.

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
import apps  # noqa: E402
import quiz  # noqa: E402
import slides  # noqa: E402

USAGE = "usage: 05_companions.py [--root DIR]"


def tree(root: Path, book: B.Book, quarto: str | None = None) -> tuple[dict[str, bytes], list[str]]:
    """(every companion file by its path in the site, every problem found). Nothing is built while
    a bank, a deck or an app configuration has a problem. `quarto` is the program that renders
    the decks and the app pages."""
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
    decks = slides.decks(root)
    for path in decks:
        problems += [f"{path.relative_to(root).as_posix()}: {p}" for p in slides.problems(root, book, path)]
    if decks and quarto is None:
        problems.append("the book has lecture decks, and rendering them needs Quarto, which is not on PATH")
    pages = apps.configs(root)
    for kind, path in pages:
        problems += [f"{path.relative_to(root).as_posix()}: {p}" for p in apps.problems(root, book, kind, path)]
    if pages and quarto is None:
        problems.append("the book has app pages, and rendering them needs Quarto, which is not on PATH")
    if problems:
        return {}, problems
    files = {quiz.page_name(nn): quiz.page(book, quiz.chapter_slug(book, nn), bank).encode("utf-8")
             for nn, bank in found}
    for path in decks:
        folder = slides.site_folder(path.parent.name)
        try:
            rendered = slides.render(slides.files(root, book, path), quarto)
        except RuntimeError as exc:
            return {}, [f"{path.relative_to(root).as_posix()}: {exc}"]
        files.update({f"{folder}/{rel}": data for rel, data in rendered.items()})
    for kind, path in pages:
        try:
            files.update(apps.render(apps.files(root, book, kind, path), quarto))
        except RuntimeError as exc:
            return {}, [f"{path.relative_to(root).as_posix()}: {exc}"]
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
    files, problems = tree(root, book, slides.quarto_binary())
    if problems:
        print(f"05_companions: {len(problems)} problem(s) in the companions; nothing was written:",
              file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1
    written, removed = write(out, files)
    print(f"05_companions: {len(files)} file(s) in {out}, {written} written, {removed} removed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
