"""Stage 06: assemble the public site in build/site/ and the hub in build/hub/.

    python code/06_assemble.py [--root DIR]

The public site is a Quarto book that lives in its own repository (book.yml,
public.site). This stage writes the whole of it, and nothing else does:

    _quarto.yml                 rendered from book.yml: title, parts, chapters, appendices
    _includes/                  the skeleton in site/_includes, the same in every book
    _includes/book-data.html    window.BOOK for the layout script: title, cover, links
    index.qmd, disclosure.qmd,  the pages in src/, with every {{< book KEY >}} filled
      license.qmd
    notebooks/<slug>.ipynb      the executed notebooks, as committed
    data/<nn>/                  the chapter data, which Colab reads from this repository
    quizzes/chNN.html,          the companions stage 05 built in build/companions/, as they are:
      slides/chNN/, apps/, ...    the quiz pages, the rendered lecture decks and app pages
    images/                     site/images, if the book has one (the cover)
    LICENSE, LICENSE-content.md the code license, and the content license from book.yml
    README.md, .gitignore       for the public repository

The hub is a Quarto website in a second repository (public.hub), written the
same way into build/hub/:

    _quarto.yml                 rendered from book.yml, with the format block of hub/
    _includes/                  the themes, code colors and stylesheet of site/_includes
    index.qmd, for-ai.qmd       src/hub.qmd and src/for-ai.qmd, with every token filled; the
                                  token quizzes lists the quiz pages stage 05 built,
                                  the token slides its lecture decks, and the token
                                  apps its Data Apps and Model Apps pages
    llms.txt, llms-full.txt,    the AI layer (code/ai_layer.py), which Quarto copies
      ai/book.json, ai/md/        as it is
    robots.txt, LICENSE, LICENSE-content.md, README.md, .gitignore

It writes only files it can rebuild, and the same inputs give the same bytes,
so the publish tool (code/tools/publish.py) can tell a file this stage changed
from a file someone edited by hand in the public repository. Quarto renders
the tree (`quarto render build/site`); this stage never runs Quarto and never
executes a notebook.

A FILE THAT IS NOT IN THE NEW TREE IS REMOVED from build/site/ and build/hub/,
except Quarto's own _site/ and .quarto/ folders. So the stage writes into
<root>/build/site and <root>/build/hub and nowhere else: it takes no output
folder, and it refuses a build/, build/site or build/hub that is a symbolic
link, which could point at a public repository or anywhere else. Only the
publish tool writes into a public repository.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import ai_layer as AI  # noqa: E402
import apps  # noqa: E402
import book as B  # noqa: E402
import chapters as CH  # noqa: E402
import quiz  # noqa: E402
import slides  # noqa: E402

USAGE = "usage: 06_assemble.py [--root DIR]"
PAGES = ("index", "disclosure", "license")
HUB_PAGES = {"hub": "index", "for-ai": "for-ai"}          # src/<name>.qmd -> build/hub/<page>.qmd
SHARED = ("theme-dark.scss", "theme-light.scss", "highlight-dark.theme", "styles.css")
OUTPUTS = ("site", "hub")
QUARTO_OWN = {"_site", ".quarto"}
COVERS = ("cover.webp", "cover.png", "cover.jpg")
HEADER = "Written by code/06_assemble.py from book.yml and src/ of the private authoring repository. " \
         "Do not edit it here: change the source and publish again."


def companions(root: Path) -> dict[str, bytes]:
    """The pages stage 05 built in build/companions/, by their path in the site; none before it runs."""
    base = root / "build" / "companions"
    if not base.is_dir():
        return {}
    return {p.relative_to(base).as_posix(): p.read_bytes() for p in sorted(base.rglob("*"))
            if p.is_file() and p.name != ".DS_Store"}


def quizzes(root: Path, book: B.Book) -> list[str]:
    """The chapters, in reading order, whose quiz page stage 05 built."""
    built = companions(root)
    return [s for s in book.slugs() if quiz.page_name(CH.nn(s)) in built]


def quiz_list(root: Path, book: B.Book) -> str:
    """The value of the token quizzes: a Markdown list of the quiz pages, or a sentence when there is none."""
    slugs = quizzes(root, book)
    if not slugs:
        return "No chapter has a quiz yet."
    site = AI.slash(book.site.url)
    return "\n".join(f"- [Chapter {CH.label(s)}. {quiz.chapter_title(CH.source(root, s))}]"
                     f"({site}{quiz.page_name(CH.nn(s))})" for s in slugs)


def decks(root: Path, book: B.Book) -> list[str]:
    """The chapters, in reading order, whose lecture deck stage 05 rendered."""
    built = companions(root)
    return [s for s in book.slugs() if f"{slides.site_folder(CH.nn(s))}/index.html" in built]


def deck_list(root: Path, book: B.Book) -> str:
    """The value of the token slides: a Markdown list of the decks, or a sentence when there is none."""
    slugs = decks(root, book)
    if not slugs:
        return "No chapter has lecture slides yet."
    site = AI.slash(book.site.url)
    return "\n".join(f"- [Chapter {CH.label(s)}. {quiz.chapter_title(CH.source(root, s))}]"
                     f"({site}{slides.site_folder(CH.nn(s))}/)" for s in slugs)


def app_pages(root: Path, book: B.Book) -> dict[str, list[str]]:
    """The kinds of app page ("data", "model") stage 05 built for each chapter, in reading order."""
    built = companions(root)
    found = {s: [k for k in apps.KINDS if apps.page_name(k, CH.nn(s)) in built] for s in book.slugs()}
    return {s: kinds for s, kinds in found.items() if kinds}


def app_list(root: Path, book: B.Book) -> str:
    """The value of the token apps: a Markdown list of the app pages, or a sentence when there is none."""
    pages = app_pages(root, book)
    if not pages:
        return "No chapter has apps yet."
    site = AI.slash(book.site.url)
    return "\n".join(f"- Chapter {CH.label(s)}. {quiz.chapter_title(CH.source(root, s))}: "
                     + ", ".join(f"[{apps.NAME[k]}]({site}{apps.page_name(k, CH.nn(s))})" for k in kinds)
                     for s, kinds in pages.items())


def page_tokens(book: B.Book, root: Path | None = None) -> dict[str, str]:
    """The tokens a page of the site may use; each is typed once, in book.yml, except the lists of
    quizzes and of lecture decks, which stage 05 decides."""
    return {
        "title": book.title,
        "subtitle": book.subtitle,
        "author": book.author,
        "year": str(book.year),
        "license_content": book.license_content,
        "license_content_url": book.license_content_url,
        "license_code": book.license_code,
        "credit": book.credit.strip(),
        "site_url": AI.slash(book.site.url),
        "site_repo_url": f"https://github.com/{book.site.repo}",
        "hub_url": AI.slash(book.hub.url),
        "hub_repo_url": f"https://github.com/{book.hub.repo}",
        "quizzes": quiz_list(root, book) if root is not None else "No chapter has a quiz yet.",
        "slides": deck_list(root, book) if root is not None else "No chapter has lecture slides yet.",
        "apps": app_list(root, book) if root is not None else "No chapter has apps yet.",
    }


def skeleton(root: Path) -> Path:
    """The site skeleton: the book's own site/, or the template's for a test book without one."""
    return root / "site" if (root / "site" / "_includes").is_dir() else ROOT / "site"


def hub_skeleton(root: Path) -> Path:
    """The hub skeleton: the book's own hub/, or the template's for a test book without one."""
    return root / "hub" if (root / "hub" / "_quarto-format.yml").is_file() else ROOT / "hub"


def cover(root: Path) -> str:
    images = skeleton(root) / "images"
    return next((f"images/{name}" for name in COVERS if (images / name).is_file()), "")


def quarto_yml(root: Path, book: B.Book) -> str:
    """_quarto.yml: the format block of the skeleton, and the book block from book.yml."""
    def nb(slug: str) -> str:
        return f"notebooks/{slug}.ipynb"

    chapters: list = ["index.qmd"]
    chapters += [{"part": p.title, "chapters": [nb(s) for s in p.chapters]} for p in book.parts]
    if book.appendices:
        # a part, not Quarto's appendices list, so no second "Appendix A" is added to a title
        chapters.append({"part": "Appendices", "chapters": [nb(s) for s in book.appendices]})
    chapters += ["disclosure.qmd", "license.qmd"]
    resources = [d + "/" for d in ("data", "images")
                 if (d == "data" and any(CH.data_dir(root, s).is_dir() for s in book.slugs()))
                 or (d == "images" and (skeleton(root) / "images").is_dir())]
    resources += sorted({rel.split("/")[0] + "/" for rel in companions(root)})
    project = {"type": "book", "output-dir": "_site",
               "render": [f"{p}.qmd" for p in PAGES] + [nb(s) for s in book.slugs()]}
    if resources:
        project["resources"] = resources
    head = {
        "title": book.title,
        **({"subtitle": book.subtitle} if book.subtitle else {}),
        "author": book.author,
        "site-url": book.site.url,
        "repo-url": f"https://github.com/{book.site.repo}",
        "repo-branch": book.site.branch,
        "repo-actions": ["source", "issue"],
        "search": True,
        "sidebar": {"style": "floating"},
        "page-footer": footer(book),
        "chapters": chapters,
    }
    data = {"project": project, "book": head, "lang": book.language,
            "execute": {"enabled": False}}
    fmt = yaml.safe_load((skeleton(root) / "_quarto-format.yml").read_text())
    data.update(fmt)
    text = yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=1000)
    return f"# {HEADER}\n# Notebooks are executed in the private repository; Quarto never runs them.\n{text}"


def footer(book: B.Book) -> dict:
    return {"center": f"© {book.year} {book.author}. Licensed under "
                      f"[{book.license_content}]({book.license_content_url})."}


def book_data(root: Path, book: B.Book) -> str:
    """window.BOOK for _includes/book-layout.html, safe inside a script element."""
    links = [{"id": "for-ai", "href": f"{AI.slash(book.hub.url)}for-ai.html", "icon": "bi-robot",
              "label": "For AI", "short": "AI"}]
    data = {"title": book.title, "cover": cover(root), "links": links}
    text = json.dumps(data, sort_keys=True, ensure_ascii=True)
    text = text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return f"<!-- {HEADER} -->\n<script>window.BOOK = {text};</script>\n"


def page(root: Path, book: B.Book, name: str) -> str:
    path = root / "src" / f"{name}.qmd"
    if not path.is_file():
        raise SystemExit(f"06_assemble: src/{name}.qmd is missing; every book has the pages "
                         f"{', '.join(p + '.qmd' for p in (*PAGES, *HUB_PAGES))}")
    tokens = page_tokens(book, root)
    text, unknown = CH.fill(path.read_text(), tokens)
    if unknown:
        raise SystemExit(f"06_assemble: src/{name}.qmd uses unknown token(s) "
                         f"{', '.join(sorted(set(unknown)))} (tokens: {', '.join(tokens)})")
    return text


def license_content(book: B.Book) -> str:
    lines = [f"# License of the content of {book.title}", "",
             f"The text, the figures and the notebooks of {book.title} are licensed under "
             f"{book.license_content}.",
             f"The terms are at {book.license_content_url}.",
             f"The code is licensed under the {book.license_code} license, in LICENSE."]
    if book.credit.strip():
        lines += ["", book.credit.strip()]
    return "\n".join(lines) + "\n"


def hub_quarto_yml(root: Path, book: B.Book) -> str:
    """_quarto.yml of the hub: a website that renders two pages and serves the AI files as they are."""
    project = {"type": "website", "output-dir": "_site", "render": [f"{p}.qmd" for p in HUB_PAGES.values()],
               "resources": ["llms.txt", "llms-full.txt", "robots.txt", "ai/**"]}
    website = {
        "title": book.title,
        "site-url": AI.slash(book.hub.url),
        "repo-url": f"https://github.com/{book.hub.repo}",
        "navbar": {"left": [{"href": "index.qmd", "text": "Home"}, {"href": "for-ai.qmd", "text": "For AI"}],
                   "right": [{"href": AI.slash(book.site.url), "text": "Read the book"}]},
        "page-footer": footer(book),
    }
    data = {"project": project, "website": website, "lang": book.language}
    data.update(yaml.safe_load((hub_skeleton(root) / "_quarto-format.yml").read_text()))
    text = yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=1000)
    return f"# {HEADER}\n{text}"


def titled(text: str, name: str) -> str:
    """A hub page with its `# ` heading moved into the front matter, where a Quarto website reads the title."""
    lines = text.split("\n")
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is None or not lines[first].startswith("# "):
        raise SystemExit(f"06_assemble: src/{name}.qmd must start with its `# ` title")
    title = lines[first][2:].strip()
    head = yaml.safe_dump({"title": title}, allow_unicode=True, width=1000)
    return f"---\n{head}---\n" + "\n".join(lines[:first] + lines[first + 1:])


def robots(book: B.Book) -> str:
    hub = AI.slash(book.hub.url)
    return f"User-agent: *\nAllow: /\n\nSitemap: {hub}sitemap.xml\n\n# For AI assistants: {hub}llms.txt\n"


def hub_readme(book: B.Book) -> str:
    hub = AI.slash(book.hub.url)
    return "\n".join([
        f"# The hub of {book.title}", "",
        f"This repository holds what readers and AI assistants use beside the book, which lives at {AI.slash(book.site.url)}.",
        f"The hub is published at {hub}.", "",
        "## For AI assistants", "",
        f"- `llms.txt` ({hub}llms.txt): a map of the book, with a guide for assistants.",
        f"- `llms-full.txt` ({hub}llms-full.txt): the whole book in one Markdown file.",
        f"- `ai/book.json` ({hub}ai/book.json): the index of parts, chapters and sections.",
        "- `ai/md/`: one Markdown file per chapter.", "",
        "## How this repository is made", "",
        "This repository is published from a private authoring repository by its publish tool,",
        "which stops when a file it wrote was changed here, so no fix is overwritten.",
        "Report a mistake in the book in the issues of the site repository,",
        f"https://github.com/{book.site.repo}/issues.",
        "`.book-publish.json` records what the tool wrote; do not edit it.", "",
        "## License", "",
        f"The content is licensed under {book.license_content} ({book.license_content_url}),",
        f"and the code under the {book.license_code} license.",
        "See LICENSE-content.md and LICENSE.", "",
    ])


def readme(book: B.Book) -> str:
    return "\n".join([
        f"# {book.title}", "",
        *([book.subtitle, ""] if book.subtitle else []),
        f"Read the book at {book.site.url}.",
        "Every chapter is a notebook with saved outputs, which opens in Google Colab from its page.",
        "Report a mistake or ask a question in the issues of this repository.", "",
        "## How this repository is made", "",
        "This repository is published from a private authoring repository, where every chapter",
        "is written, executed and checked before it reaches this one.",
        "A fix made here by hand is welcome, and it is ported back to the sources before the",
        "next publish: the publish tool stops when a file it wrote was changed here, and it",
        "lists the file, so no fix is overwritten.",
        "`.book-publish.json` records what the tool wrote; do not edit it.", "",
        "## License", "",
        f"The content is licensed under {book.license_content} ({book.license_content_url}),",
        f"and the code under the {book.license_code} license.",
        "See LICENSE-content.md and LICENSE.", "",
    ])


def tree(root: Path) -> dict[str, bytes]:
    """Every file of the site, by path; the same inputs give the same bytes."""
    book = B.load(root / "book.yml", root=root)
    files: dict[str, bytes] = {}
    base = skeleton(root)
    for path in sorted((base / "_includes").rglob("*")):
        if path.is_file():
            files[f"_includes/{path.relative_to(base / '_includes').as_posix()}"] = path.read_bytes()
    if (base / "images").is_dir():
        for path in sorted((base / "images").rglob("*")):
            if path.is_file() and not path.name.startswith("."):
                files[f"images/{path.relative_to(base / 'images').as_posix()}"] = path.read_bytes()
    files["_includes/book-data.html"] = book_data(root, book).encode()
    files["_quarto.yml"] = quarto_yml(root, book).encode()
    for name in PAGES:
        files[f"{name}.qmd"] = page(root, book, name).encode()
    for slug in book.slugs():
        nb = CH.notebook(root, slug)
        if not nb.is_file():
            raise SystemExit(f"06_assemble: notebooks/{slug}.ipynb is missing; run code/run_all.py")
        files[f"notebooks/{slug}.ipynb"] = nb.read_bytes()
        for path in CH.data_files(root, slug):
            files[path.relative_to(root).as_posix()] = path.read_bytes()
    for rel, data in companions(root).items():
        if rel in files or rel.split("/")[0] in {"_includes", "notebooks", "data", "images"}:
            raise SystemExit(f"06_assemble: build/companions/{rel} would replace a file of the site")
        files[rel] = data
    files.update(common(root, book))
    files["README.md"] = readme(book).encode()
    return files


def common(root: Path, book: B.Book) -> dict[str, bytes]:
    """The files both public repositories carry: the two licenses and a .gitignore."""
    return {
        "LICENSE": (root / "LICENSE").read_bytes() if (root / "LICENSE").is_file() else (ROOT / "LICENSE").read_bytes(),
        "LICENSE-content.md": license_content(book).encode(),
        ".gitignore": b"# Quarto's render output and cache; the website is published with quarto publish.\n"
                      b"_site/\n.quarto/\n",
    }


def hub_tree(root: Path) -> dict[str, bytes]:
    """Every file of the hub, by path; the same inputs give the same bytes."""
    book = B.load(root / "book.yml", root=root)
    files: dict[str, bytes] = {}
    includes = skeleton(root) / "_includes"
    for name in SHARED:
        files[f"_includes/{name}"] = (includes / name).read_bytes()
    files["_quarto.yml"] = hub_quarto_yml(root, book).encode()
    for name, target in HUB_PAGES.items():
        files[f"{target}.qmd"] = titled(page(root, book, name), name).encode()
    for slug in book.slugs():
        if not CH.notebook(root, slug).is_file():
            raise SystemExit(f"06_assemble: notebooks/{slug}.ipynb is missing; run code/run_all.py")
    files.update(AI.files(root, book, {name: page(root, book, name) for name in ("index", "disclosure")},
                          quizzes(root, book), decks(root, book), app_pages(root, book)))
    files["robots.txt"] = robots(book).encode()
    files.update(common(root, book))
    files["README.md"] = hub_readme(book).encode()
    return files


def write(out: Path, files: dict[str, bytes]) -> tuple[int, int]:
    """Make `out` hold exactly `files` (Quarto's own folders aside); (written, removed)."""
    if (out / ".git").exists():
        raise SystemExit(f"06_assemble: {out} is a git checkout; this stage writes only into "
                         "build/, and only code/tools/publish.py writes into a public repository")
    out.mkdir(parents=True, exist_ok=True)
    removed = 0
    for path in sorted(out.rglob("*"), reverse=True):
        rel = path.relative_to(out)
        if rel.parts[0] in QUARTO_OWN:
            continue
        if path.is_symlink() or path.is_file():
            if rel.as_posix() not in files:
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


def targets(root: Path) -> dict[str, Path]:
    """<root>/build/site and <root>/build/hub, the only folders this stage writes, refused when a link."""
    build = root / "build"
    for path in (build, *(build / name for name in OUTPUTS)):
        if path.is_symlink():
            raise SystemExit(f"06_assemble: {path} is a symbolic link; build/ must be a plain folder "
                             "of this book, because the stage deletes what it did not write there")
    return {name: build / name for name in OUTPUTS}


def main(argv: list[str]) -> int:
    root, extra = CH.cli(argv, USAGE)
    if extra:
        sys.exit(USAGE)
    outs = targets(root)
    try:
        trees = {"site": tree(root), "hub": hub_tree(root)}
    except B.BookError as exc:
        print(exc, file=sys.stderr)
        return 1
    for name in OUTPUTS:
        written, removed = write(outs[name], trees[name])
        print(f"06_assemble: {len(trees[name])} file(s) in {outs[name]}, {written} written, {removed} removed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
