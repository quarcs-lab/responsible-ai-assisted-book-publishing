"""Stage 06: the public site assembled from book.yml, src/ and the notebooks (issue #15).

The notebooks here are built by stage 02 and given a saved output by hand, so
no kernel is needed. The render test needs Quarto and skips where it is not
installed. The build job of CI installs it and sets BOOK_REQUIRE_QUARTO=1,
which makes a missing Quarto a failure, because a skipped test is not a
passed test.
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import nbformat
import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "scripts" / "tests" / "fixtures" / "book"
sys.path.insert(0, str(REPO / "code"))
import chapters as CH  # noqa: E402

spec = importlib.util.spec_from_file_location("assemble_06", REPO / "code" / "06_assemble.py")
A = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = A
spec.loader.exec_module(A)


def with_notebooks(root: Path) -> Path:
    """Give every chapter of the fixture a notebook with one saved output."""
    book = CH.load(root)
    (root / "notebooks").mkdir(exist_ok=True)
    for slug in book.slugs():
        nb = CH.build(root, book, slug)
        code = next(c for c in nb.cells if c.cell_type == "code")
        code.outputs = [nbformat.v4.new_output("stream", name="stdout", text=f"saved output of {slug}\n")]
        code.execution_count = 1
        nbformat.write(nb, root / "notebooks" / f"{slug}.ipynb")
    return root


@pytest.fixture
def book(tmp_path):
    root = tmp_path / "book"
    shutil.copytree(FIXTURE, root)
    return with_notebooks(root)


def assemble(root, *args):
    return subprocess.run([sys.executable, str(REPO / "code" / "06_assemble.py"), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=120)


def test_quarto_yml_is_the_book_of_book_yml(book):
    q = yaml.safe_load(A.tree(book)["_quarto.yml"])
    assert q["book"]["title"] == "Fixture Book" and q["book"]["author"] == "Test Author"
    assert q["book"]["repo-url"] == "https://github.com/example-org/fixture-site"
    assert q["book"]["chapters"] == [
        "index.qmd",
        {"part": "Part I", "chapters": ["notebooks/ch01-alpha.ipynb", "notebooks/ch02-beta.ipynb"]},
        "disclosure.qmd", "license.qmd"]
    assert q["project"]["render"] == ["index.qmd", "disclosure.qmd", "license.qmd",
                                      "notebooks/ch01-alpha.ipynb", "notebooks/ch02-beta.ipynb"]
    assert q["project"]["resources"] == ["data/"]
    assert q["execute"] == {"enabled": False}
    assert "include-in-header" in q["format"]["html"]
    assert "CC BY-NC 4.0" in q["book"]["page-footer"]["center"]


def test_appendices_are_a_part_of_their_own(book):
    text = (book / "book.yml").read_text().replace(
        "      chapters: [ch01-alpha, ch02-beta]\n  appendices: []",
        "      chapters: [ch01-alpha]\n  appendices: []")
    (book / "book.yml").write_text(text)
    source = (book / "src" / "ch02-beta.qmd").read_text().replace("# 2. Beta", "# A. Beta")
    (book / "src" / "ch02-beta.qmd").unlink()
    (book / "src" / "appA-beta.qmd").write_text(source)
    (book / "book.yml").write_text(text.replace("appendices: []", "appendices: [appA-beta]"))
    with_notebooks(book)
    chapters = yaml.safe_load(A.tree(book)["_quarto.yml"])["book"]["chapters"]
    assert {"part": "Appendices", "chapters": ["notebooks/appA-beta.ipynb"]} in chapters


def test_the_pages_have_every_token_filled(book):
    files = A.tree(book)
    for name in ("index.qmd", "disclosure.qmd", "license.qmd"):
        assert b"{{<" not in files[name], name
    assert b"This is Fixture Book, by Test Author." in files["index.qmd"]
    assert b"(https://creativecommons.org/licenses/by-nc/4.0/)" in files["license.qmd"]
    assert b"https://github.com/example-org/fixture-site" in files["license.qmd"]


def test_the_real_pages_use_only_known_tokens():
    files = A.tree(REPO)
    assert all(b"{{<" not in files[f"{p}.qmd"] for p in A.PAGES)
    hub = A.hub_tree(REPO)
    assert all(b"{{<" not in hub[f"{p}.qmd"] for p in A.HUB_PAGES.values())


def test_the_hub_carries_its_pages_the_ai_layer_and_the_licenses(book):
    files = A.hub_tree(book)
    assert {"index.qmd", "for-ai.qmd", "llms.txt", "llms-full.txt", "ai/book.json", "ai/md/preface.md",
            "ai/md/disclosure.md", "ai/md/ch01-alpha.md", "ai/md/ch02-beta.md", "robots.txt", "LICENSE",
            "LICENSE-content.md", "README.md", ".gitignore", "_quarto.yml"} <= set(files)
    assert {f"_includes/{n}" for n in A.SHARED} <= set(files)
    assert files["_includes/theme-dark.scss"] == (REPO / "site" / "_includes" / "theme-dark.scss").read_bytes()
    assert not any(k.startswith(("notebooks/", "data/", "src/")) for k in files)
    assert files["index.qmd"].startswith(b"---\ntitle: The hub of Fixture Book\n---\n")
    assert b"https://github.com/example-org/fixture-hub" in files["index.qmd"]
    assert b"https://example-org.github.io/fixture-hub/llms.txt" in files["robots.txt"]


def test_the_hub_renders_two_pages_and_serves_the_ai_files_as_they_are(book):
    q = yaml.safe_load(A.hub_tree(book)["_quarto.yml"])
    assert q["project"]["type"] == "website"
    assert q["project"]["render"] == ["index.qmd", "for-ai.qmd"]
    assert {"llms.txt", "llms-full.txt", "robots.txt", "ai/**"} == set(q["project"]["resources"])
    assert q["website"]["site-url"] == "https://example-org.github.io/fixture-hub/"
    assert q["website"]["navbar"]["right"] == [{"href": "https://example-org.github.io/fixture-site/",
                                                "text": "Read the book"}]
    assert "include-in-header" not in q["format"]["html"]   # no chart, so no plotly.js


def test_the_site_links_to_the_for_ai_page_of_the_hub(book):
    html = A.tree(book)["_includes/book-data.html"].decode()
    data = json.loads(re.search(r"window.BOOK = (\{.*\});", html).group(1))
    assert data["links"] == [{"id": "for-ai", "href": "https://example-org.github.io/fixture-hub/for-ai.html",
                              "icon": "bi-robot", "label": "For AI", "short": "AI"}]


def test_the_site_carries_the_notebooks_the_data_and_the_licenses(book):
    files = A.tree(book)
    assert files["notebooks/ch01-alpha.ipynb"] == (book / "notebooks" / "ch01-alpha.ipynb").read_bytes()
    assert any(k.startswith("data/ch01/") for k in files)
    assert not any(k.startswith("data/ch02") for k in files)
    assert files["LICENSE"] == (REPO / "LICENSE").read_bytes()
    assert b"CC BY-NC 4.0" in files["LICENSE-content.md"]
    assert b"_site/" in files[".gitignore"] and b".book-publish.json" in files["README.md"]
    assert not any(k.startswith(("src/", "build/", ".venv")) for k in files)


@pytest.mark.parametrize("change,message", [
    (lambda b: (b / "src" / "disclosure.qmd").unlink(), "src/disclosure.qmd is missing"),
    (lambda b: (b / "src" / "for-ai.qmd").unlink(), "src/for-ai.qmd is missing"),
    (lambda b: (b / "src" / "hub.qmd").write_text("Text before the title.\n# Hub\n"), "must start with its"),
    (lambda b: (b / "notebooks" / "ch02-beta.ipynb").unlink(), "notebooks/ch02-beta.ipynb is missing"),
    (lambda b: (b / "src" / "index.qmd").write_text("# Preface\n\n{{< book colour >}}\n"), "unknown token(s) colour"),
])
def test_a_missing_or_broken_input_stops_the_stage(book, change, message):
    change(book)
    r = assemble(book)
    assert r.returncode != 0 and message in r.stdout + r.stderr


def test_the_same_inputs_give_the_same_bytes(book):
    first = assemble(book)
    assert first.returncode == 0, first.stderr
    before = {p: p.read_bytes() for p in (book / "build").rglob("*") if p.is_file()}
    second = assemble(book)
    assert second.stdout.count("0 written, 0 removed") == 2
    assert before == {p: p.read_bytes() for p in (book / "build").rglob("*") if p.is_file()}


def test_a_file_that_left_the_tree_is_removed_but_quarto_output_stays(book):
    assert assemble(book).returncode == 0
    site = book / "build" / "site"
    (site / "stray.qmd").write_text("left over\n")
    (site / "_site").mkdir()
    (site / "_site" / "index.html").write_text("rendered\n")
    r = assemble(book)
    assert "1 removed" in r.stdout
    assert not (site / "stray.qmd").exists() and (site / "_site" / "index.html").exists()


def test_it_writes_only_into_build_site_of_its_book(book, tmp_path):
    elsewhere = tmp_path / "public-site"
    elsewhere.mkdir()
    (elsewhere / "CNAME").write_text("book.example.org\n")
    r = assemble(book, "--out", str(elsewhere))           # no output folder can be named
    assert r.returncode != 0 and "usage" in r.stdout + r.stderr
    (book / "build").symlink_to(elsewhere, target_is_directory=True)
    r = assemble(book)                                    # nor reached through a link
    assert r.returncode != 0 and "is a symbolic link" in r.stdout + r.stderr
    (book / "build").unlink()
    (book / "build").mkdir()
    (book / "build" / "hub").symlink_to(elsewhere, target_is_directory=True)
    r = assemble(book)                                    # the hub folder neither
    assert r.returncode != 0 and "is a symbolic link" in r.stdout + r.stderr
    assert sorted(p.name for p in elsewhere.iterdir()) == ["CNAME"]


def test_book_data_cannot_leave_its_script_element(book):
    (book / "book.yml").write_text((book / "book.yml").read_text().replace(
        'title: "Fixture Book"', 'title: "A </script><script>alert(1)</script> & co"'))
    html = A.tree(book)["_includes/book-data.html"].decode()
    assert html.count("</script>") == 1 and "<script>alert" not in html
    data = json.loads(re.search(r"window.BOOK = (\{.*\});", html).group(1))
    assert data["title"] == "A </script><script>alert(1)</script> & co"


def test_plotly_head_pins_the_plotly_js_of_the_notebook_environment():
    head = (REPO / "site" / "_includes" / "plotly-head.html").read_text()
    version = re.search(r"plotly-(\d+\.\d+\.\d+)\.min\.js", head).group(1)
    integrity = re.search(r'integrity="sha384-([^"]+)"', head).group(1)
    bundled = sorted(REPO.glob(".venv-nb/lib/python*/site-packages/plotly/package_data/plotly.min.js"))
    if not bundled:
        pytest.skip(".venv-nb/ is not built here (CI never builds it)")
    data = bundled[0].read_bytes()
    assert f"plotly.js v{version}".encode() in data[:200]
    assert base64.b64encode(hashlib.sha384(data).digest()).decode() == integrity


def test_quarto_renders_the_assembled_site_with_its_saved_outputs(book):
    if shutil.which("quarto") is None:
        if os.environ.get("BOOK_REQUIRE_QUARTO"):
            pytest.fail("BOOK_REQUIRE_QUARTO is set and Quarto is not installed")
        pytest.skip("Quarto is not installed here")
    assert assemble(book).returncode == 0
    r = subprocess.run(["quarto", "render", str(book / "build" / "site")], capture_output=True, text=True,
                       timeout=600)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    out = book / "build" / "site" / "_site"
    page = (out / "notebooks" / "ch01-alpha.html").read_text()
    assert "saved output of ch01-alpha" in page
    assert "Fixture Book" in (out / "index.html").read_text()
    assert (out / "license.html").is_file() and (out / "disclosure.html").is_file()


def test_quarto_renders_the_hub_and_copies_the_ai_files_unchanged(book):
    if shutil.which("quarto") is None:
        if os.environ.get("BOOK_REQUIRE_QUARTO"):
            pytest.fail("BOOK_REQUIRE_QUARTO is set and Quarto is not installed")
        pytest.skip("Quarto is not installed here")
    assert assemble(book).returncode == 0
    hub = book / "build" / "hub"
    r = subprocess.run(["quarto", "render", str(hub)], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    out = hub / "_site"
    for name in ("llms.txt", "llms-full.txt", "robots.txt", "ai/book.json", "ai/md/ch01-alpha.md"):
        assert (out / name).read_bytes() == (hub / name).read_bytes(), name
    assert "<title>For AI" in (out / "for-ai.html").read_text()
    assert not (out / "ai" / "md" / "ch01-alpha.html").exists()   # served, never rendered
