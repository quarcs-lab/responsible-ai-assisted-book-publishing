"""The AI layer of the hub: chapter Markdown, llms.txt, llms-full.txt and book.json (issue #17).

The notebooks are built by stage 02 and given outputs by hand, one of each
kind a chapter makes, so no kernel is needed. The render test needs Quarto; it
skips without it, except in the build job of CI, which sets BOOK_REQUIRE_QUARTO.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import nbformat
import pytest

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "scripts" / "tests" / "fixtures" / "book"
sys.path.insert(0, str(REPO / "code"))
import ai_layer as A  # noqa: E402
import book as B  # noqa: E402
import chapters as CH  # noqa: E402

SENTENCE = "The value grew by 50% from 2020 to 2022."


def out_markdown(text):
    return nbformat.v4.new_output("display_data", data={"text/markdown": text, "text/plain": "<Markdown>"})


def with_outputs(root: Path) -> Path:
    """Notebooks whose cells carry what an executed chapter carries: printed text, Markdown, a figure."""
    book = CH.load(root)
    (root / "notebooks").mkdir(exist_ok=True)
    for slug in book.slugs():
        nb = CH.build(root, book, slug)
        for cell in nb.cells:
            if cell.cell_type != "code":
                continue
            tags = cell.metadata.get("tags", [])
            if "helper" in tags:
                cell.outputs = [nbformat.v4.new_output("stream", name="stdout", text="helper ready\n"),
                                nbformat.v4.new_output("stream", name="stderr", text="a warning\n")]
            elif "drawing" in tags:
                cell.outputs = [nbformat.v4.new_output("display_data", data={
                    "application/vnd.plotly.v1+json": {"data": []}, "text/html": "<div>plot</div>",
                    "text/plain": "Figure({'data': []})"})]
            else:
                cell.outputs = [out_markdown(SENTENCE if slug == "ch01-alpha" else f"A result of {slug}.")]
        nbformat.write(nb, root / "notebooks" / f"{slug}.ipynb")
    return root


@pytest.fixture
def book(tmp_path):
    root = tmp_path / "book"
    shutil.copytree(FIXTURE, root)
    return with_outputs(root)


def layer(root: Path) -> dict[str, str]:
    book = B.load(root / "book.yml", root=root)
    pages = {n: CH.fill((root / "src" / f"{n}.qmd").read_text(), {
        "title": book.title, "author": book.author})[0] for n in ("index", "disclosure")}
    return {k: v.decode() for k, v in A.files(root, book, pages).items()}


def test_the_layer_has_every_file(book):
    assert sorted(layer(book)) == ["ai/book.json", "ai/md/ch01-alpha.md", "ai/md/ch02-beta.md",
                                   "ai/md/disclosure.md", "ai/md/preface.md", "llms-full.txt", "llms.txt"]


def test_a_chapter_keeps_its_prose_its_analysis_and_its_printed_results(book):
    md = layer(book)["ai/md/ch01-alpha.md"]
    assert md.startswith("# 1. Alpha\n\n*Chapter 1 of Fixture Book, by Test Author")
    assert SENTENCE in md                                         # a number exists only as an output
    assert "values = pd.read_csv" in md                           # the code of the analysis stays
    assert "## Learning goals" in md and "### 1.2.1 Reading the file" in md


def test_a_chapter_drops_helper_and_drawing_code_figures_and_warnings(book):
    md = layer(book)["ai/md/ch01-alpha.md"]
    assert "@title" not in md and "def data(name)" not in md     # helper and drawing code
    assert "Figure(" not in md and "<div>plot</div>" not in md    # a figure, even its text form
    assert "a warning" not in md                                  # stderr
    assert "helper ready" in md                                   # what a reader sees printed stays
    assert "<!--" not in md and "{python}" not in md and "\n:::" not in md


def test_every_address_is_absolute(book):
    files = layer(book)
    for name, text in files.items():
        for url in re.findall(r"\]\(([^)]+)\)", text):
            assert url.startswith("https://"), (name, url)
    assert "https://example-org.github.io/fixture-site/notebooks/ch01-alpha.html" in files["ai/md/ch01-alpha.md"]


def test_llms_txt_follows_the_format_and_lists_every_chapter_in_order(book):
    text = layer(book)["llms.txt"]
    lines = text.splitlines()
    assert lines[0] == "# Fixture Book" and lines[1] == "" and lines[2].startswith("> ")
    assert "## Start here" in lines and "## Part I" in lines
    chapters = [ln for ln in lines if re.match(r"- \[\d+\. ", ln)]
    assert [re.search(r"ai/md/([a-z0-9-]+)\.md", ln).group(1) for ln in chapters] == ["ch01-alpha", "ch02-beta"]
    assert "Cite the book as: Test Author" in text


def test_llms_full_holds_the_preface_and_every_chapter(book):
    files = layer(book)
    full = files["llms-full.txt"]
    assert full.startswith("# Fixture Book\n")
    for name in ("preface", "ch01-alpha", "ch02-beta"):
        assert files[f"ai/md/{name}.md"] in full, name
    assert full.index("# 1. Alpha") < full.index("# 2. Beta")


def test_book_json_indexes_chapters_and_sections(book):
    data = json.loads(layer(book)["ai/book.json"])
    assert data["title"] == "Fixture Book" and data["license"]["content"] == "CC BY-NC 4.0"
    [part] = data["parts"]
    alpha, beta = part["chapters"]
    assert (alpha["id"], alpha["label"], alpha["title"]) == ("ch01-alpha", "1", "Alpha")
    assert alpha["colab_url"].startswith("https://colab.research.google.com/github/example-org/fixture-site/")
    assert {"level": 2, "title": "1.1 Setup",
            "url": "https://example-org.github.io/fixture-site/notebooks/ch01-alpha.html#setup"} in alpha["sections"]
    assert beta["markdown_url"] == "https://example-org.github.io/fixture-hub/ai/md/ch02-beta.md"


def test_an_appendix_is_its_own_part_and_says_so(book):
    yml = book / "book.yml"
    yml.write_text(yml.read_text().replace("chapters: [ch01-alpha, ch02-beta]\n  appendices: []",
                                           "chapters: [ch01-alpha]\n  appendices: [appA-beta]"))
    src = (book / "src" / "ch02-beta.qmd").read_text().replace("# 2. Beta", "# A. Beta")
    (book / "src" / "ch02-beta.qmd").unlink()
    (book / "src" / "appA-beta.qmd").write_text(src)
    with_outputs(book)
    files = layer(book)
    assert json.loads(files["ai/book.json"])["parts"][-1]["title"] == "Appendices"
    assert "*Appendix A of Fixture Book" in files["ai/md/appA-beta.md"]
    assert "## Appendices" in files["llms.txt"]


def test_the_same_inputs_give_the_same_bytes(book):
    assert layer(book) == layer(book)


# Each expected id is what `quarto pandoc -f markdown -t html` (Quarto 1.8.27) wrote for the heading.
@pytest.mark.parametrize("text,attrs,expected", [
    ("1.1 Setup", None, "setup"),
    ("Fig. 1: the values", None, "fig.-1-the-values"),
    ("The *golden* rule", None, "the-golden-rule"),
    ("Growth of $k$ and `y`", None, "growth-of-k-and-y"),
    ("Intro", "#sec-intro .unnumbered", "sec-intro"),
    ("2024", None, "section"),
    ("¿Por qué crece?", None, "por-qué-crece"),
    ("The $\\alpha$ share", None, "the-alpha-share"),
    ("Growth $k^{\\alpha}$ now", None, "growth-kalpha-now"),
    ("Steady state $k^*$", None, "steady-state-k"),
    ("Rate $g_A$", None, "rate-g_a"),
])
def test_anchor_is_the_identifier_pandoc_writes(text, attrs, expected):
    assert A.anchor(text, attrs, {}) == expected


def test_a_repeated_heading_gets_a_numbered_anchor():
    seen = {}
    assert [A.anchor("Data", None, seen) for _ in range(3)] == ["data", "data-1", "data-2"]


@pytest.mark.parametrize("link,expected", [
    ("[a](disclosure.qmd)", "[a](https://ex.org/b/disclosure.html)"),
    ("[a](../license.qmd#terms)", "[a](https://ex.org/license.html#terms)"),
    ("[a](#setup)", "[a](https://ex.org/b/page.html#setup)"),
    ("[a](https://other.org/x)", "[a](https://other.org/x)"),
    ("[a](mailto:x@y.org)", "[a](mailto:x@y.org)"),
    ("![a](fig.png)", "![a](https://ex.org/b/fig.png)"),
])
def test_relative_links_point_at_the_website(link, expected):
    assert A.absolute(link, "https://ex.org/b/page.html") == expected


def test_every_section_anchor_exists_in_the_rendered_chapter_pages(book):
    if shutil.which("quarto") is None:
        if os.environ.get("BOOK_REQUIRE_QUARTO"):
            pytest.fail("BOOK_REQUIRE_QUARTO is set and Quarto is not installed")
        pytest.skip("Quarto is not installed here")
    beta = book / "src" / "ch02-beta.qmd"
    beta.write_text(beta.read_text() + "\n## Growth of $k^{\\alpha}$ and `y`\n\nText.\n\n"
                    "### Rate $g_A$ in snake_case and _emphasis_\n\nText.\n\n### Data\n\nText.\n\n"
                    "### Data\n\nText.\n\n### Read [the data](#data) {#sec-read}\n\nText.\n")
    with_outputs(book)
    r = subprocess.run([sys.executable, str(REPO / "code" / "06_assemble.py"), "--root", str(book)],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    r = subprocess.run(["quarto", "render", str(book / "build" / "site")], capture_output=True, text=True,
                       timeout=600)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    data = json.loads(layer(book)["ai/book.json"])
    checked = 0
    for part in data["parts"]:
        for chapter in part["chapters"]:
            html = (book / "build" / "site" / "_site" / "notebooks" / f"{chapter['id']}.html").read_text()
            ids = set(re.findall(r'\bid="([^"]+)"', html))
            for section in chapter["sections"]:
                assert section["url"].split("#", 1)[1] in ids, section
                checked += 1
    assert checked >= 13
