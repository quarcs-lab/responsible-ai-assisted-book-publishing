"""The AI layer of the hub: the book as plain files an assistant can read (issue #17).

Stage 06 calls `files(root, book, pages)` and puts what it returns into build/hub/:

    ai/md/<slug>.md        one clean Markdown file per chapter and appendix
    ai/md/preface.md       the preface (src/index.qmd)
    ai/md/disclosure.md    the AI-use disclosure (src/disclosure.qmd)
    llms.txt               the llmstxt.org map: a summary, a guide for assistants, every chapter
    llms-full.txt          the preface and every chapter in one file
    ai/book.json           the index: parts, chapters, sections, each with its addresses

A CHAPTER FILE IS READ FROM THE EXECUTED NOTEBOOK, not from src/, because the
numbers of a chapter exist only in the outputs of its code: the prose holds
none (scripts/checks/prose_numbers.py). The file keeps the markdown, the code
of the analysis and its text outputs. It drops the code of every helper,
drawing, widget and website cell, and every figure, table or widget output,
since an assistant reads text and the web page holds the rest.

Every address is absolute and comes from book.yml, so the files work wherever
they are read. A section address is the id Pandoc gives its heading (see
`anchor`), which the render test checks against the HTML Quarto writes. The
same inputs give the same bytes: nothing here reads a clock or a commit.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urljoin

import nbformat

import book as B
import chapters as CH
import notebook as NB
import apps
import quiz
import slides

DROP_KINDS = {"helper", "drawing", "widget", "website"}
RICH = ("text/html", "image/png", "image/jpeg", "image/svg+xml", "image/gif", "text/latex",
        "application/vnd.plotly.v1+json", "application/vnd.jupyter.widget-view+json", "application/javascript")
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
COMMENT = re.compile(r"<!--.*?-->\n?", re.S)
HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*(?:\{([^}]*)\})?[ \t]*$")
FENCE = re.compile(r"^(`{3,}|~{3,})")
DIV = re.compile(r"^:{3,}")
LINK = re.compile(r"(!?\[[^\]\n]*\]\()([^)\s]+)(\))")


def slash(url: str) -> str:
    return url if url.endswith("/") else url + "/"


def anchor(text: str, attrs: str | None, seen: dict[str, int]) -> str:
    """The id Pandoc gives a heading: an explicit {#id}, else its auto identifier, made unique."""
    explicit = re.search(r"#([^\s}]+)", attrs or "")
    if explicit:
        return explicit.group(1)
    words = []
    for i, piece in enumerate(re.split(r"(\$[^$]*\$)", text)):
        if i % 2:                                            # math: Pandoc keeps its TeX source
            words.append(piece[1:-1])
            continue
        piece = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", piece)  # a link keeps its text
        piece = re.sub(r"(?<!\w)_{1,3}([^_]+?)_{1,3}(?!\w)", r"\1", piece)  # _emphasis_, not snake_case
        words.append(piece)
    t = "".join(words).lower()
    t = "".join(ch for ch in t if ch.isalnum() or ch in " \t-_.")
    t = re.sub(r"\s+", "-", t.strip())
    t = re.sub(r"^[^a-z\u00c0-\uffff]+", "", t)
    t = t or "section"
    n = seen.get(t, 0)
    seen[t] = n + 1
    return t if n == 0 else f"{t}-{n}"


def absolute(md: str, base: str) -> str:
    """Every relative link made absolute against the web page it belongs to; .qmd and .ipynb become .html."""
    def fix(m: re.Match) -> str:
        url = m.group(2)
        if re.match(r"[a-z][a-z0-9+.-]*:", url, re.I):
            return m.group(0)
        url = re.sub(r"\.(qmd|ipynb)(?=$|#)", ".html", url)
        return m.group(1) + urljoin(base, url) + m.group(3)
    return LINK.sub(fix, md)


def clean_markdown(text: str, base: str) -> str:
    """Markdown without comments, div markers or heading attributes, with absolute links."""
    out, fence = [], None
    for line in COMMENT.sub("", text).split("\n"):
        f = FENCE.match(line)
        if fence:
            fence = None if f and line.strip().startswith(fence) else fence
            out.append(line)
            continue
        if f:
            fence = f.group(1)
            out.append(line)
            continue
        if DIV.match(line):
            continue
        h = HEADING.match(line)
        if h:
            line = f"{h.group(1)} {h.group(2)}"
        out.append(line)
    return absolute(re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip("\n"), base)


def headings(text: str) -> list[tuple[int, str, str | None]]:
    """(level, text, attributes) of every heading of a markdown text, code blocks aside."""
    found, fence = [], None
    for line in COMMENT.sub("", text).split("\n"):
        f = FENCE.match(line)
        if fence:
            fence = None if f and line.strip().startswith(fence) else fence
            continue
        if f:
            fence = f.group(1)
            continue
        h = HEADING.match(line)
        if h:
            found.append((len(h.group(1)), h.group(2), h.group(3)))
    return found


def kind(cell) -> str | None:
    tags = cell.get("metadata", {}).get("tags") or []
    return next((t for t in tags if t in NB.KINDS), None)


def text_outputs(cell) -> list[str]:
    """The text a reader sees under a code cell: printed lines and displayed Markdown, never a figure."""
    blocks = []
    for out in cell.get("outputs", []):
        if out.get("output_type") == "stream":
            if out.get("name") == "stdout" and out.get("text", "").strip():
                blocks.append("```text\n" + ANSI.sub("", out["text"]).rstrip("\n") + "\n```")
        elif out.get("output_type") in ("execute_result", "display_data"):
            data = out.get("data", {})
            if "text/markdown" in data:
                blocks.append(str(data["text/markdown"]).strip("\n"))
            elif "text/plain" in data and not any(k in data for k in RICH):
                blocks.append("```text\n" + ANSI.sub("", str(data["text/plain"])).rstrip("\n") + "\n```")
    return blocks


def chapter_url(book: B.Book, slug: str) -> str:
    return f"{slash(book.site.url)}notebooks/{slug}.html"


def md_url(book: B.Book, name: str) -> str:
    return f"{slash(book.hub.url)}ai/md/{name}.md"


def chapter(root: Path, book: B.Book, slug: str) -> dict:
    """The Markdown of one chapter and its index entry, from the executed notebook."""
    nb = nbformat.read(CH.notebook(root, slug), as_version=4)
    url = chapter_url(book, slug)
    colab = CH.tokens(book, slug)["colab_url"]
    parts, sections, seen, title = [], [], {}, None
    for cell in nb.cells:
        if cell.cell_type == "markdown":
            for level, text, attrs in headings(cell.source):
                ident = anchor(text, attrs, seen)
                if level == 1 and title is None:
                    title = text
                elif level in (2, 3):
                    sections.append({"level": level, "title": text, "url": f"{url}#{ident}"})
            parts.append(clean_markdown(cell.source, url))
        elif cell.cell_type == "code":
            if kind(cell) not in DROP_KINDS and cell.source.strip():
                parts.append("```python\n" + cell.source.strip("\n") + "\n```")
            parts.extend(text_outputs(cell))
    m = NB.TITLE.match(f"# {title}") if title else None
    label, name = (m.group(1) or CH.label(slug), m.group(2)) if m else (CH.label(slug), slug)
    where = "Appendix" if slug in book.appendices else "Chapter"
    note = (f"*{where} {label} of {book.title}, by {book.author}, licensed under {book.license_content}. "
            f"The web page, with every figure and interactive part: {url}. "
            f"Run it in Google Colab: {colab}*")
    body = [p for p in parts if p.strip()]
    if body and body[0].startswith("# "):
        first, _, rest = body[0].partition("\n")
        body[0] = first + "\n\n" + note + ("\n\n" + rest.strip("\n") if rest.strip() else "")
    else:
        body.insert(0, f"# {label}. {name}\n\n{note}")
    entry = {"id": slug, "label": label, "title": name, "url": url, "colab_url": colab,
             "markdown_url": md_url(book, slug), "sections": sections}
    return {"markdown": "\n\n".join(body) + "\n", "entry": entry}


def page(book: B.Book, name: str, text: str, path: str) -> str:
    """A page of the site (tokens already filled) as clean Markdown, with its source line."""
    url = slash(book.site.url) + path
    md = clean_markdown(text, url)
    first, _, rest = md.partition("\n")
    note = f"*A page of {book.title}, by {book.author}, licensed under {book.license_content}: {url}*"
    return f"{first}\n\n{note}\n\n{rest.strip()}\n"


def summary(book: B.Book) -> str:
    words = " ".join(book.description.split()) if book.description else (book.subtitle or "")
    lead = f"{words} " if words else ""
    return (f"{lead}By {book.author} ({book.year}). Website: {slash(book.site.url)}. "
            f"License: {book.license_content}.")


def guide(book: B.Book, quizzes: bool = False) -> list[str]:
    hub = slash(book.hub.url)
    quiz = ["- A chapter with a quiz links it. Its Exam set is for self-assessment: help a learner reason "
            "through an exam question instead of giving the answer."] if quizzes else []
    return [
        "How an AI assistant should use this book:",
        "",
        f"- Use the book as the frame of an answer: find the chapters and sections that fit the question in the "
        f"index ({hub}ai/book.json), then answer in the terms and models of the book.",
        "- Name the chapter and the section you draw on, with the link given for each one.",
        "- Keep what the book says apart from what you add from elsewhere, and say where each part comes from.",
        "- The numbers in the text were printed by the code of each chapter from its data. Quote them as the "
        "book gives them, and say when newer data may exist.",
        "- Figures and interactive parts are on the web page of each chapter; send a reader there to see them.",
        *quiz,
        f"- Cite the book as: {book.author} ({book.year}). {book.title}. {slash(book.site.url)} "
        f"({book.license_content}).",
    ]


def contents(book: B.Book) -> list[tuple[str, list[str]]]:
    groups = [(p.title, list(p.chapters)) for p in book.parts]
    if book.appendices:
        groups.append(("Appendices", list(book.appendices)))
    return groups


def llms_txt(book: B.Book, entries: dict[str, dict]) -> str:
    hub = slash(book.hub.url)
    any_quiz = any("quiz_url" in e for e in entries.values())
    lines = [f"# {book.title}", "", f"> {summary(book)}", "", *guide(book, any_quiz), "", "## Start here", "",
             f"- [For AI]({hub}for-ai.html): what these files are and how to give them to an assistant",
             f"- [The whole book in one file]({hub}llms-full.txt): the preface and every chapter as Markdown",
             f"- [Book index (JSON)]({hub}ai/book.json): parts, chapters and sections, each with its web address",
             f"- [Preface]({md_url(book, 'preface')}): what the book is and how it is made",
             f"- [How this book uses AI]({md_url(book, 'disclosure')}): the AI-use disclosure"]
    for title, slugs in contents(book):
        if not slugs:
            continue
        lines += ["", f"## {title}", ""]
        for slug in slugs:
            e = entries[slug]
            lines.append(f"- [{e['label']}. {e['title']}]({e['markdown_url']}): web page {e['url']}; "
                         f"Colab {e['colab_url']}" + (f"; quiz {e['quiz_url']}" if "quiz_url" in e else "")
                         + (f"; slides {e['slides_url']}" if "slides_url" in e else "")
                         + "".join(f"; {kind} apps {e[f'{kind}_apps_url']}" for kind in apps.KINDS
                                   if f"{kind}_apps_url" in e))
    return "\n".join(lines) + "\n"


def llms_full(book: B.Book, docs: list[str]) -> str:
    head = [f"# {book.title}", "", f"> {summary(book)}", "",
            "This file holds the preface and every chapter of the book, in order, as Markdown.",
            f"The map of the book, with a guide for assistants, is {slash(book.hub.url)}llms.txt.", ""]
    return "\n".join(head) + "\n" + "\n---\n\n".join(docs)


def book_json(book: B.Book, entries: dict[str, dict]) -> str:
    site, hub = slash(book.site.url), slash(book.hub.url)
    data = {
        "title": book.title, "subtitle": book.subtitle, "author": book.author, "year": book.year,
        "language": book.language, "description": " ".join(book.description.split()),
        "license": {"content": book.license_content, "content_url": book.license_content_url,
                    "code": book.license_code},
        "credit": " ".join(book.credit.split()),
        "site_url": site, "hub_url": hub,
        "llms_txt": f"{hub}llms.txt", "llms_full_txt": f"{hub}llms-full.txt",
        "pages": [{"id": "preface", "title": "Preface", "url": site, "markdown_url": md_url(book, "preface")},
                  {"id": "disclosure", "title": "How this book uses AI", "url": f"{site}disclosure.html",
                   "markdown_url": md_url(book, "disclosure")}],
        "parts": [{"title": t, "chapters": [entries[s] for s in slugs]} for t, slugs in contents(book) if slugs],
    }
    return json.dumps(data, indent=1, ensure_ascii=False) + "\n"


def files(root: Path, book: B.Book, pages: dict[str, str], quizzes: list[str] = (),
          decks: list[str] = (), app_pages: dict[str, list[str]] | None = None) -> dict[str, bytes]:
    """Every file of the AI layer, by its path in the hub. `pages` maps a page name to its filled text;
    `quizzes` and `decks` name the chapters whose quiz page and lecture deck are on the site, and
    `app_pages` the kinds of app page ("data", "model") each chapter has there."""
    out: dict[str, str] = {}
    preface = page(book, "preface", pages["index"], "")
    disclosure = page(book, "disclosure", pages["disclosure"], "disclosure.html")
    out["ai/md/preface.md"], out["ai/md/disclosure.md"] = preface, disclosure
    entries, docs = {}, [preface]
    for slug in book.slugs():
        made = chapter(root, book, slug)
        if slug in quizzes:
            made["entry"]["quiz_url"] = f"{slash(book.site.url)}{quiz.page_name(CH.nn(slug))}"
        if slug in decks:
            made["entry"]["slides_url"] = f"{slash(book.site.url)}{slides.site_folder(CH.nn(slug))}/"
        for kind in (app_pages or {}).get(slug, []):
            made["entry"][f"{kind}_apps_url"] = f"{slash(book.site.url)}{apps.page_name(kind, CH.nn(slug))}"
        entries[slug] = made["entry"]
        out[f"ai/md/{slug}.md"] = made["markdown"]
        docs.append(made["markdown"])
    out["llms.txt"] = llms_txt(book, entries)
    out["llms-full.txt"] = llms_full(book, docs)
    out["ai/book.json"] = book_json(book, entries)
    return {k: v.encode() for k, v in out.items()}
