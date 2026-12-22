#!/usr/bin/env python3
"""The apps of the book: two code-free pages beside a chapter (issue #31).

A Data Apps page holds every interactive data chart of a chapter, and a Model Apps page
every interactive model figure, plus the data charts whose slider moves a model parameter.
The charts are the saved outputs of the executed notebook, so a page runs no code and
cannot disagree with its chapter. What a page adds is written by hand in one file per
chapter and kind:

    companions/apps/data_apps/chNN.json    {"apps": [{match, title, hint}]}
    companions/apps/model_apps/chNN.json   {"apps": [{match, title, hint, equations, where?, takeaway}]}

`match` is a piece of the code of the chart's cell, and it must match exactly one chart.
A page holds, under the chapter's own "##" section headings and in chapter order:

  Data Apps                                 Model Apps
  ### <title>                               ### <title>
  *<hint>*                                  *<hint>*
                                            $$ <equation> $$ ... (and the "where" line)
  <the saved interactive chart>             <the saved interactive chart>
                                            **Takeaway.** <takeaway>
  **Sources.** ...  (the chapter's note)    **Source.** ...  (the chapter's note)

A chart is a code cell with a saved Plotly output, and its note is the first markdown cell
after it; the code cells right after a chart (a second chart, a key-numbers table) share the
note. A data chart's note starts "**Sources.**" or "**Source.** Data", and any other
"**Source.**" note marks a model chart. On a data page, a run of code cells above a data
note gives its website versions ("# @title Website version"), or, when it has none, all of
its charts. On a model page, every model chart must have an entry, and a data chart is there
only when an entry names it (a hybrid).

page() builds a page as a notebook, with fixed cell ids so that a rebuild changes nothing.
Its front matter carries the format of the site (site/_quarto-format.yml), because a Quarto
book renders only its chapters: render() runs `quarto render` on the page alone, in a
scratch folder that holds the site's _includes/, and keeps the HTML and its _files/ folder.
The page leaves out _includes/book-data.html, which stage 06 writes for the book's sidebar:
a page rendered on its own has none, and the layout script reads a missing window.BOOK as
empty.

    .venv/bin/python code/apps.py list data 5     # the data charts of Chapter 5, to write its config
    .venv/bin/python code/apps.py list model 5    # its model charts, hybrid candidates and equations

Ported from build_data_apps.py and build_model_apps.py of the write-data-apps and
write-model-apps skills of macro102 (commit 38fffa2). The walk, the page layout and the
checks of a config are unchanged. The badge helpers, the editing of _quarto.yml and the
writing into the site are left out: a chapter writes its badges with tokens, stage 05
renders the pages, and stage 06 puts them on the site.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import nbformat
import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import book as B  # noqa: E402
import chapters as CH  # noqa: E402
import notebook as NB  # noqa: E402

KINDS = ("data", "model")
FOLDER = {"data": "data_apps", "model": "model_apps"}
NAME = {"data": "Data Apps", "model": "Model Apps"}
PAGE = CH.APPS_PAGE                          # a page in the site: apps/ch05-model-apps.html
KEYS = {"data": ({"match", "title", "hint"}, set()),
        "model": ({"match", "title", "hint", "equations", "takeaway"}, {"where"})}
BOOK_DATA = "_includes/book-data.html"       # written by stage 06 for the book's sidebar only
# slider labels of data charts that pick a period, a place or a view, not a model parameter
NOT_A_PARAMETER = re.compile(r"year|period|countr|date|decade|region|group|episode|crash|recession|since|"
                             r"measure|forecast|deaths|averages|^data$", re.I)
INTRO = {
    "data": "Explore the data of {what} {num} without any code. Every chart below is live: hover over it "
            "to read the values, and use its buttons, menus and sliders to change what it shows.",
    "model": "Explore the models of {what} {num} without any code. Every chart below is live: move its slider "
             "to change one part of the model and watch the curves respond, and hover over a line to read its values.",
}
SEE_ALSO = {
    "data": "the data of the chapter without code.",
    "model": "the models of the chapter without code.",
}


# ---- where things are -----------------------------------------------------------------------
def config_path(root: Path, kind: str, nn: str) -> Path:
    return root / "companions" / "apps" / FOLDER[kind] / f"{nn}.json"


def configs(root: Path) -> list[tuple[str, Path]]:
    """(kind, path) of every configuration, data before model, each in name order."""
    out = []
    for kind in KINDS:
        folder = root / "companions" / "apps" / FOLDER[kind]
        out += [(kind, p) for p in sorted(folder.glob("*.json"))] if folder.is_dir() else []
    return out


def page_name(kind: str, nn: str) -> str:
    """The path of a page in the site: apps/ch05-model-apps.html."""
    return PAGE.format(nn=nn, kind=kind)


def skeleton(root: Path) -> Path:
    """The site skeleton: the book's own site/, or the template's for a test book without one
    (as code/06_assemble.py reads it)."""
    return root / "site" if (root / "site" / "_includes").is_dir() else CH.ROOT / "site"


def chapter_slug(book: B.Book, nn: str) -> str | None:
    return next((s for s in book.slugs() if CH.nn(s) == nn), None)


# ---- the walk -------------------------------------------------------------------------------
def has_chart(x) -> bool:
    return x.cell_type == "code" and any("plotly" in "".join(o.get("data", {}).get("text/html", ""))
                                         for o in x.get("outputs", []))


def is_data_note(x) -> bool:
    """The note under a data chart: "**Sources.** ..." or "**Source.** Data: ..."."""
    return x.cell_type == "markdown" and (x.source.startswith("**Sources.**") or x.source.startswith("**Source.** Data"))


def note_text(note) -> str:
    """The note of a chart: the first paragraph of its cell (hints and "Your turn" may share it)."""
    return note.source.strip().split("\n\n")[0]


def section_of(x) -> str | None:
    return x.source.split("\n")[0][3:].strip() if x.cell_type == "markdown" and x.source.startswith("## ") else None


def find_data_apps(nb) -> list[tuple]:
    """(section heading, chart cell, note cell) for every data app, in chapter order. A data note
    covers the run of code cells right above it; the run's website versions are its apps, and a
    run without one gives its charts."""
    apps, section, run = [], None, []
    for x in nb.cells:
        if x.cell_type == "code":
            run.append((section, x))
            continue
        if is_data_note(x):
            charts = [(s, c) for s, c in run if has_chart(c)]
            web = [(s, c) for s, c in charts if c.source.startswith("# @title Website version")]
            apps += [(s, c, x) for s, c in (web or charts)]
        run = []
        section = section_of(x) or section
    return apps


def find_charts(nb) -> list[tuple]:
    """(section heading, chart cell, note cell, kind) for every chart with a note, in chapter order;
    kind is "model" or "data"."""
    charts, section = [], None
    for i, x in enumerate(nb.cells):
        section = section_of(x) or section
        if not has_chart(x):
            continue
        j = i + 1
        while j < len(nb.cells) and nb.cells[j].cell_type == "code":
            j += 1
        note = nb.cells[j] if j < len(nb.cells) else None
        if note is None or note.cell_type != "markdown" or not note.source.startswith("**Source"):
            continue
        model = note.source.startswith("**Source.**") and \
            not note.source[len("**Source.**"):].lstrip().startswith("Data:")
        charts.append((section, x, note, "model" if model else "data"))
    return charts


# ---- a configuration ------------------------------------------------------------------------
def load(path: Path) -> dict:
    """A configuration; ValueError names the file when it is not JSON."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"{path.name}: not valid JSON: {exc}") from None


def entry_problems(kind: str, e) -> list[str]:
    """What is wrong with one entry of a configuration."""
    if not isinstance(e, dict):
        return ["every entry must be an object"]
    where = f"the entry {e.get('match')!r}"
    need, may = KEYS[kind]
    out = [f"{where}: '{k}' must be a non-empty string" for k in sorted(need - {"equations"})
           if not isinstance(e.get(k), str) or not e[k].strip()]
    if "where" in e and (not isinstance(e["where"], str) or not e["where"].strip()):
        out.append(f"{where}: 'where' must be a non-empty string when it is given")
    if kind == "model":
        eqs = e.get("equations")
        if not isinstance(eqs, list) or not eqs or not all(isinstance(q, str) and q.strip() for q in eqs):
            out.append(f"{where}: 'equations' must be a list of one or more LaTeX strings")
        elif any("\\tag" in q or "$$" in q for q in eqs):
            out.append(f"{where}: equations carry no \\tag and no $$ (the page adds the $$)")
    extra = set(e) - need - may
    if extra:
        out.append(f"{where}: unknown keys {sorted(extra)}")
    return out


def matched(kind: str, nb, entries: list[dict]) -> tuple[list[tuple], list[str]]:
    """([(section, chart, note, entry)] in chapter order, problems): every app must match exactly
    one entry, and every entry exactly one app."""
    found = [(s, c, n, "data") for s, c, n in find_data_apps(nb)] if kind == "data" else find_charts(nb)
    out, problems, used = [], [], set()
    for sec, chart, note, what in found:
        hits = [k for k, e in enumerate(entries) if e["match"] in chart.source]
        if kind == "model" and what == "data" and not hits:
            continue                                    # a data chart no entry names: not a hybrid
        first = chart.source.splitlines()[0] if chart.source else ""
        if len(hits) != 1:
            problems.append(f"the {what} chart starting {first!r} matches {len(hits)} entries "
                            f"(it must match exactly one)")
            continue
        if hits[0] in used:
            problems.append(f"the entry {entries[hits[0]]['match']!r} matches more than one chart; make it longer")
            continue
        used.add(hits[0])
        out.append((sec, chart, note, entries[hits[0]]))
    unused = [entries[k]["match"] for k in range(len(entries)) if k not in used]
    if unused:
        problems.append(f"entries that match no chart: {unused}")
    return out, problems


def problems(root: Path, book: B.Book, kind: str, path: Path) -> list[str]:
    """What stops a page from being built: its file names no chapter of book.yml, it is not a
    valid configuration, its notebook is missing, or its entries and the charts do not pair."""
    nn = path.stem
    slug = chapter_slug(book, nn)
    if slug is None:
        return [f"{nn} is not a chapter or appendix of book.yml"]
    try:
        config = load(path)
    except ValueError as exc:
        return [str(exc)]
    entries = config.get("apps") if isinstance(config, dict) else None
    if not isinstance(entries, list) or not entries:
        return ['it must be {"apps": [...]} with one entry or more']
    out = [p for e in entries for p in entry_problems(kind, e)]
    if out:
        return out
    notebook = CH.notebook(root, slug)
    if not notebook.is_file():
        return [f"there is no executed notebook {notebook.relative_to(root)} to take its charts from"]
    return matched(kind, nbformat.read(notebook, as_version=4), entries)[1]


# ---- the page -------------------------------------------------------------------------------
def book_format(root: Path) -> dict:
    """The site's html format, with its _includes/ paths made relative to apps/, without the
    sidebar data of the book, with a wider column for the 860-pixel charts and no Code button."""
    fmt = yaml.safe_load((skeleton(root) / "_quarto-format.yml").read_text(encoding="utf-8"))["format"]["html"]
    fmt.setdefault("grid", {})["body-width"] = "990px"
    fmt["code-tools"] = False

    def up(v):
        if isinstance(v, str):
            return "../" + v if v.startswith("_includes/") else v
        if isinstance(v, list):
            return [up(x) for x in v if x != BOOK_DATA]
        if isinstance(v, dict):
            return {k: up(x) for k, x in v.items()}
        return v
    return up(fmt)


def chapter_title(nb) -> tuple[str, str]:
    """(number, title) from the first "# " heading of the notebook: ('5', 'The Solow Growth Model')."""
    for x in nb.cells:
        if x.cell_type == "markdown":
            m = NB.TITLE.match(x.source.split("\n")[0])
            if m:
                return m.group(1) or "", m.group(2).strip()
    return "", ""


def page(root: Path, book: B.Book, kind: str, path: Path):
    """(the page as a notebook, its number of apps); the configuration must have no problem."""
    nn = path.stem
    slug = chapter_slug(book, nn)
    nb = nbformat.read(CH.notebook(root, slug), as_version=4)
    pairs, found = matched(kind, nb, load(path)["apps"])
    if found:
        raise ValueError("; ".join(found))
    what = "Appendix" if nn.startswith("app") else "Chapter"
    num, title = chapter_title(nb)
    num = num or CH.label(slug)
    chapter_page = f"../notebooks/{slug}.html"
    front = {"title": f"{what} {num} {NAME[kind]}", "subtitle": title, "echo": False,
             "execute": {"enabled": False}, "format": {"html": book_format(root)}}
    other = "model" if kind == "data" else "data"
    intro = (INTRO[kind].format(what=what, num=num) +
             f"\n\n[← Back to {what} {num}: {title}]({chapter_page})")
    if config_path(root, other, nn).is_file():
        intro += (f"\n\nSee also: [{what} {num} {NAME[other]}]({nn}-{other}-apps.html), "
                  f"{SEE_ALSO[other]}")
    cells = [nbformat.v4.new_raw_cell("---\n" + yaml.safe_dump(front, sort_keys=False, allow_unicode=True,
                                                              width=200) + "---"),
             nbformat.v4.new_markdown_cell(intro)]
    section = None
    for sec, chart, note, e in pairs:
        if sec != section:
            section = sec
            cells.append(nbformat.v4.new_markdown_cell(f"## {sec}"))
        head = f"### {e['title']}\n\n*{e['hint']}*"
        if kind == "model":
            head += "\n\n" + "\n\n".join(f"$$\n{q.strip()}\n$$" for q in e["equations"])
            if e.get("where"):
                head += f"\n\n{e['where'].strip()}"
        cells.append(nbformat.v4.new_markdown_cell(head))
        cell = nbformat.v4.new_code_cell(f"#| echo: false\n# {NAME[kind][:-1]}: {e['title']}")
        cell.outputs = chart.outputs
        cells.append(cell)
        text = note_text(note)
        if kind == "model":
            cells.append(nbformat.v4.new_markdown_cell(f"**Takeaway.** {e['takeaway'].strip()}"))
            # the page shows no tag numbers: an "equation (n)" in the note links to the chapter's Model overview
            text = re.sub(r"\bequation \((\d+)\)", rf"[equation (\1)]({chapter_page}#model-overview) of the chapter", text)
        cells.append(nbformat.v4.new_markdown_cell(text))
    for k, x in enumerate(cells):
        x.id = f"cell-{k:03d}"                   # fixed ids, so a rebuild changes nothing
    meta = {k: nb.metadata[k] for k in ("kernelspec", "language_info") if k in nb.metadata}
    return nbformat.v4.new_notebook(cells=cells, metadata=meta), len(pairs)


def files(root: Path, book: B.Book, kind: str, path: Path) -> dict[str, bytes]:
    """Every file of the scratch folder a page is rendered in, by its path there: the page
    notebook under apps/, and the site's _includes/."""
    nn = path.stem
    notebook = page(root, book, kind, path)[0]
    out = {f"apps/{nn}-{kind}-apps.ipynb": (nbformat.writes(notebook) + "\n").encode("utf-8")}
    base = skeleton(root) / "_includes"
    for p in sorted(base.rglob("*")):
        if p.is_file() and not p.name.startswith("."):
            out[f"_includes/{p.relative_to(base).as_posix()}"] = p.read_bytes()
    return out


def render(work_files: dict[str, bytes], quarto: str) -> dict[str, bytes]:
    """Render the one page notebook among `work_files` with Quarto in a scratch folder, and return
    the HTML page and its _files/ folder, by their path in the site."""
    pages = [rel for rel in work_files if rel.startswith("apps/") and rel.endswith(".ipynb")]
    if len(pages) != 1:
        raise ValueError(f"render takes the files of one page, got {len(pages)} page notebooks")
    name = pages[0][:-len(".ipynb")]
    with tempfile.TemporaryDirectory(prefix="apps-") as tmp:
        work = Path(tmp)
        for rel, data in work_files.items():
            (work / rel).parent.mkdir(parents=True, exist_ok=True)
            (work / rel).write_bytes(data)
        done = subprocess.run([quarto, "render", pages[0]], cwd=work, capture_output=True, text=True)
        if done.returncode != 0 or not (work / f"{name}.html").is_file():
            raise RuntimeError("quarto render failed:\n" + (done.stderr or done.stdout)[-3000:])
        keep = (f"{name}.html", f"{name}_files/")
        return {p.relative_to(work).as_posix(): p.read_bytes() for p in sorted(work.rglob("*"))
                if p.is_file() and p.relative_to(work).as_posix().startswith(keep)}


# ---- the listing an author writes a configuration from --------------------------------------
def figure_json(chart) -> tuple[dict, bool]:
    """(layout, has frames) of the saved Plotly chart in a code cell."""
    html = "".join(next(o for o in chart.outputs if "plotly" in "".join(o.get("data", {}).get("text/html", "")))
                   ["data"]["text/html"])
    dec = json.JSONDecoder()

    def value_after_comma(i):                     # the JSON value after the next comma
        i = html.index(",", i) + 1
        while html[i].isspace():
            i += 1
        return dec.raw_decode(html, i)
    _, end = value_after_comma(html.index("Plotly.newPlot("))   # data (after the div id)
    layout, _ = value_after_comma(end)
    return layout, "Plotly.addFrames" in html


def controls(chart) -> list[str]:
    """A short description of the chart's controls, for writing its hint."""
    layout, frames = figure_json(chart)
    out = []
    for m in layout.get("updatemenus", []):
        labels = [b.get("label", "") for b in m.get("buttons", [])]
        if any(b.get("method") == "animate" for b in m.get("buttons", [])):
            out.append("play/pause buttons")
        else:
            out.append(f"{m.get('type', 'dropdown')} ({len(labels)}): " + ", ".join(labels[:6]) +
                       (" ..." if len(labels) > 6 else ""))
    for s in layout.get("sliders", []):
        steps = [st.get("label", "") for st in s.get("steps", [])]
        prefix = s.get("currentvalue", {}).get("prefix", "").strip(" =")
        out.append(f"slider '{prefix}' ({len(steps)} steps): " + ", ".join(steps[:6]) +
                   (" ..." if len(steps) > 6 else ""))
    if layout.get("xaxis", {}).get("rangeslider", {}).get("visible"):
        out.append("rangeslider under the x axis")
    if frames:
        out.append("animation frames")
    return out or ["hover only"]


def heading_of(nb, chart) -> tuple[str, str]:
    """The figure heading (###) above a chart and the #### sub-heading it sits under, if any."""
    i = next(i for i, x in enumerate(nb.cells) if x is chart)
    heads = [x.source.split("\n")[0] for x in nb.cells[:i]
             if x.cell_type == "markdown" and re.match(r"#{3,4} ", x.source)]
    fig = next((h for h in reversed(heads) if h.startswith("### ")), "")
    sub = heads[-1] if heads and heads[-1].startswith("#### ") else ""
    return fig, sub


def tagged_equations(nb) -> list[tuple[str, str]]:
    """(tag, LaTeX) of every tagged display equation in the Model overview."""
    out, inside = [], False
    for x in nb.cells:
        if x.cell_type != "markdown":
            continue
        if x.source.startswith("## "):
            inside = re.match(r"## (?:\d+\.\d+ )?Model overview", x.source) is not None
        if inside:
            for m in re.finditer(r"\$\$(.*?)\$\$", x.source, re.S):
                tag = re.search(r"\\tag\{([^}]*)\}", m.group(1))
                if tag:
                    out.append((tag.group(1), " ".join(m.group(1).replace(tag.group(0), "").split())))
    return out


def describe(nb, chart, sec: str, note=None) -> list[str]:
    fig, sub = heading_of(nb, chart)
    lines = [f"    section:  {sec}", f"    figure:   {fig}"] + ([f"    under:    {sub}"] if sub else [])
    lines.append(f"    match:    {chart.source.splitlines()[0]!r}")
    if note is not None:
        lines.append(f"    note:     {note.source[:70]!r}")
    return lines + ["    controls: " + "; ".join(controls(chart))]


def listing(kind: str, nn: str, nb) -> list[str]:
    """What an author needs to write companions/apps/<kind>_apps/<nn>.json."""
    if kind == "data":
        apps = find_data_apps(nb)
        out = [f"{nn}: {len(apps)} data apps"]
        for k, (sec, chart, _) in enumerate(apps, 1):
            out += ["", f"[{k}]"] + describe(nb, chart, sec)
        return out
    charts = find_charts(nb)
    models = [x for x in charts if x[3] == "model"]
    out = [f"{nn}: {len(models)} model apps"]
    for k, (sec, chart, note, _) in enumerate(models, 1):
        out += ["", f"[{k}]"] + describe(nb, chart, sec, note)
    hybrids = []
    for sec, chart, _, what in charts:
        if what == "data":
            layout, _ = figure_json(chart)
            labels = [s.get("currentvalue", {}).get("prefix", "").strip(" =:") for s in layout.get("sliders", [])]
            if any(lab and not NOT_A_PARAMETER.search(lab) for lab in labels):
                hybrids.append((sec, chart))
    out += ["", f"hybrid candidates (data charts with a slider that may be a model parameter): {len(hybrids)}"]
    for sec, chart in hybrids:
        out += ["", "[h]"] + describe(nb, chart, sec)
    eqs = tagged_equations(nb)
    out += ["", f"Model overview equations with a tag: {len(eqs)}"] + [f"  ({tag}) {q}" for tag, q in eqs]
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[0] != "list" or argv[1] not in KINDS:
        print("usage: apps.py list {data|model} <chapter number or folder name: 5, ch05>", file=sys.stderr)
        return 2
    book = CH.load()
    arg = argv[2]
    nn = f"ch{int(arg):02d}" if arg.isdigit() else (f"app{arg}" if re.fullmatch(r"[A-Z]", arg) else arg)
    slug = chapter_slug(book, nn)
    if slug is None:
        print(f"apps: book.yml has no chapter or appendix {arg!r}", file=sys.stderr)
        return 1
    notebook = CH.notebook(CH.ROOT, slug)
    if not notebook.is_file():
        print(f"apps: there is no executed notebook {notebook.relative_to(CH.ROOT)}", file=sys.stderr)
        return 1
    print("\n".join(listing(argv[1], nn, nbformat.read(notebook, as_version=4))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
