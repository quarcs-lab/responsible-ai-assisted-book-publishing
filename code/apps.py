#!/usr/bin/env python3
"""build_data_apps.py — a code-free "Data Apps" page per chapter, and its badge in the chapter.

usage: .venv/bin/python -I build_data_apps.py <chapters: 2 | 2-5 | 2,4,7-9 | all> [--list | --check]

--list   print each data app the chapter has (section, figure heading, the code line to use as "match",
         its controls), to write data_apps/chNN.json from. Writes nothing.
--check  report what would change (exit 1 if anything is out of date or the config is missing).

Reads the executed notebook macro102-site/notebooks/chNN-*.ipynb and writes
macro102-site/apps/chNN-data-apps.ipynb, a page that holds, for every data app of the chapter:

  ## <chapter section>                      <- the chapter's own section headings, in order
  ### <title>                               <- from data_apps/chNN.json
  <one-line hint>                          <- from data_apps/chNN.json
  <the saved interactive chart>            <- the website version, its code hidden
  **Sources.** ...                         <- copied verbatim from the chapter (the note's paragraph only)

A data app is a code cell with a saved Plotly chart followed directly by a "**Sources.**" note (the
data figures). Model figures end with "**Source.** Adapted from ..." and are left out. Every data app
must match exactly one entry of data_apps/chNN.json (a substring of its code), and every entry one app.
A chapter without data apps gets no page and no badge (a stale page or badge is removed).

It also puts the "Open Data Apps" badge after the other badges in the first cell of
src/chNN-*.qmd and of the notebook (a markdown-only sync, as write-slides' link_deck.py does). The apps
badges always end the Colab badge line as Data Apps, then Model Apps (write-model-apps reuses these
helpers), and the page links to the chapter's Model Apps page when write-model-apps has a config for it.

A Quarto book renders only its chapters, so the page is rendered on its own, like the lecture decks:
its front matter carries the book's html format from _quarto.yml (same dark/light themes, styles and
Plotly includes), publish.sh renders apps/*.ipynb before the book, and _quarto.yml lists apps/ as a
resource so the rendered pages are copied into _site. The page is not listed in the book's chapters.
"""
import json
import os
import re
import sys

import nbformat
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
CONFIG_DIR = os.path.join(SKILL_DIR, "data_apps")
sys.path.insert(0, os.path.join(SKILL_DIR, "..", "write-notebook", "scripts"))
import nbcommon as C  # noqa: E402

BADGE_ALT = "Open Data Apps"
BADGE_IMG = "https://img.shields.io/badge/Open-Data_Apps-16a085?logo=plotly&logoColor=white"
# the apps badges, in the order they end the Colab badge line, right after the Lecture Slides badge
# (write-ahaslides adds the first, write-model-apps the third, write-quiz the fourth, write-pwt-snapshots
# and write-weo-snapshots the last two). "Open Country Snapshots" is the PWT Snapshots badge's old name:
# kept so that write-pwt-snapshots' link_chapters.py can remove it
APPS_BADGES = ["Open Interactive Slides", BADGE_ALT, "Open Model Apps", "Open Quiz", "Open Country Snapshots",
               "Open PWT Snapshots", "Open WEO Snapshots", "Open GMD Snapshots"]
MODEL_CONFIG_DIR = os.path.join(SKILL_DIR, "..", "write-model-apps", "model_apps")


def page_url(c):
    return C.SITE["pages_url"].rstrip("/") + f"/apps/{C.nn(c)}-data-apps.html"


def page_path(c):
    return os.path.join(C.site_root(), "apps", f"{C.nn(c)}-data-apps.ipynb")


def note_text(note):
    """The chart's Sources note: the first paragraph of its cell (in some chapters "What to notice", hints and
    "Your turn" share the cell, and they stay out of the page)."""
    return note.source.strip().split("\n\n")[0]


def book_format():
    """The book's html format, with its _includes/ paths made relative to apps/."""
    fmt = yaml.safe_load(open(os.path.join(C.site_root(), "_quarto.yml")))["format"]["html"]
    # without the book's sidebar the article column is narrower: widen it so the charts (860 px) fit
    fmt.setdefault("grid", {})["body-width"] = "990px"
    # a code-free page: no "Code" (view source) button
    fmt["code-tools"] = False

    def up(v):
        if isinstance(v, str):
            return "../" + v if v.startswith("_includes/") else v
        if isinstance(v, list):
            return [up(x) for x in v]
        if isinstance(v, dict):
            return {k: up(x) for k, x in v.items()}
        return v
    return up(fmt)


def is_data_note(x):
    """The note under a data chart: "**Sources.** ..." or, in some chapters, "**Source.** Data: ..."
    (model figures say "**Source.** Adapted from ..." and are not data apps)."""
    return x.cell_type == "markdown" and (x.source.startswith("**Sources.**") or x.source.startswith("**Source.** Data"))


def find_apps(nb):
    """(section heading, chart cell, sources cell) for every data app, in chapter order.

    A data note covers the run of code cells right above it: a chart, sometimes a key-numbers table or a
    second chart. The run's website versions ("# @title Website version") are its apps; a run without one
    (a chart drawn only once, like Ch1 Fig. 2) gives its charts."""
    apps, section, run = [], None, []
    for x in nb.cells:
        if x.cell_type == "code":
            run.append((section, x))
            continue
        if is_data_note(x):
            charts = [(s, c) for s, c in run
                      if any("plotly" in "".join(o.get("data", {}).get("text/html", "")) for o in c.get("outputs", []))]
            web = [(s, c) for s, c in charts if c.source.startswith("# @title Website version")]
            apps += [(s, c, x) for s, c in (web or charts)]
        run = []
        if x.source.startswith("## "):
            section = x.source.split("\n")[0][3:].strip()
    return apps


def build_page(c, nb, config):
    apps = find_apps(nb)
    entries = config["apps"]
    used = set()
    cells = []
    what = "Appendix" if c.get("appendix") else "Chapter"
    chapter_page = "../notebooks/" + os.path.basename(C.notebook_path(c)).replace(".ipynb", ".html")
    front = {"title": f"{what} {c['num']} Data Apps", "subtitle": c["title"], "echo": False,
             "execute": {"enabled": False}, "format": {"html": book_format()}}
    cells.append(nbformat.v4.new_raw_cell(
        "---\n" + yaml.safe_dump(front, sort_keys=False, allow_unicode=True, width=200) + "---"))
    cells.append(nbformat.v4.new_markdown_cell(
        f"Explore the data of {what} {c['num']} without any code. Every chart below is live: hover over it "
        "to read the values, and use its buttons, menus and sliders to change what it shows.\n\n"
        f"[← Back to {what} {c['num']}: {c['title']}]({chapter_page})" +
        (f"\n\nSee also: [{what} {c['num']} Model Apps]({C.nn(c)}-model-apps.html), the chapter's models without code."
         if os.path.exists(os.path.join(MODEL_CONFIG_DIR, f"{C.nn(c)}.json")) else "")))
    section = None
    for sec, chart, sources in apps:
        hits = [k for k, e in enumerate(entries) if e["match"] in chart.source]
        if len(hits) != 1:
            C.die(f"the data app starting {chart.source.splitlines()[0]!r} matches {len(hits)} entries of "
                  f"data_apps/{C.nn(c)}.json (it must match exactly one)")
        if hits[0] in used:
            C.die(f"data_apps/{C.nn(c)}.json: the entry {entries[hits[0]]['match']!r} matches more than one data app; "
                  "make its match longer")
        e = entries[hits[0]]
        used.add(hits[0])
        if sec != section:
            section = sec
            cells.append(nbformat.v4.new_markdown_cell(f"## {sec}"))
        cells.append(nbformat.v4.new_markdown_cell(f"### {e['title']}\n\n*{e['hint']}*"))
        cell = nbformat.v4.new_code_cell(f"#| echo: false\n# Data app: {e['title']}")
        cell.outputs = chart.outputs
        cells.append(cell)
        cells.append(nbformat.v4.new_markdown_cell(note_text(sources)))
    unused = [entries[k]["match"] for k in range(len(entries)) if k not in used]
    if unused:
        C.die(f"entries of data_apps/{C.nn(c)}.json match no data app: {unused}")
    for k, x in enumerate(cells):
        x.id = f"cell-{k:03d}"                   # fixed ids, so a rebuild changes nothing
    page = nbformat.v4.new_notebook(cells=cells, metadata=nb.metadata)
    return page, len(apps)


def badge_pattern(alt):
    return r"[ \t]*\[!\[" + re.escape(alt) + r"\]\([^)]*\)\]\([^)]*\)"


def set_apps_badge(c, first, alt, badge):
    """The first cell with the apps badge `alt` set to `badge` (None: removed). The apps badges end the Colab
    badge line as Data Apps, then Model Apps, whichever of the two scripts ran last (after link_deck.py)."""
    found = {a: m.group(0).strip() for a in APPS_BADGES for m in [re.search(badge_pattern(a), first)] if m}
    found.pop(alt, None)
    if badge:
        found[alt] = badge
    text = first
    for a in APPS_BADGES:
        text = re.sub(badge_pattern(a), "", text)
    if not found:
        return text
    lines = text.split("\n")
    colab = next((i for i, l in enumerate(lines) if C.colab_url(c) in l), None)
    if colab is None:
        C.die("first cell has no Open-AI-Notebook badge")
    lines[colab] = lines[colab].rstrip() + "".join(" " + found[a] for a in APPS_BADGES if a in found)
    return "\n".join(lines)


def new_first_cell(c, first, keep=True):
    """The first cell with the Data Apps badge (keep=False: without it)."""
    return set_apps_badge(c, first, BADGE_ALT, f"[![{BADGE_ALT}]({BADGE_IMG})]({page_url(c)})" if keep else None)


def sync_src(c, check, new_first):
    """Apply new_first (first cell -> new first cell) to src/chNN-*.qmd; True if it changes."""
    p = C.source_path(c)
    src = open(p).read()
    head, sep, rest = src.partition("<!-- cell -->")
    new = new_first(head)
    if new == head:
        return False
    if not check:
        open(p, "w").write(new + sep + rest)
    return True


def sync_notebook(c, check, new_first):
    """Apply new_first to the first cell of the executed notebook (a markdown-only change)."""
    p = C.notebook_path(c)
    nb = nbformat.read(p, as_version=4)
    new = new_first(nb.cells[0].source)
    if new == nb.cells[0].source:
        return False
    if not check:
        nb.cells[0].source = new
        nbformat.write(nb, p)
    return True


def sync_page(c, check):
    cfg = os.path.join(CONFIG_DIR, f"{C.nn(c)}.json")
    if not os.path.exists(cfg):
        C.die(f"no data_apps/{C.nn(c)}.json (the title and hint of each data app); "
              f"run with --list and write it first")
    page, n = build_page(c, nbformat.read(C.notebook_path(c), as_version=4), json.load(open(cfg)))
    p = page_path(c)
    new = nbformat.writes(page) + "\n"
    old = open(p).read() if os.path.exists(p) else None
    print(f"  {n} data apps")
    if new == old:
        return False
    if not check:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(new)
    return True


def sync_quarto(check):
    p = os.path.join(C.site_root(), "_quarto.yml")
    y = open(p).read()
    if re.search(r"^  resources:\s*\n(    [-#].*\n)*?    - apps/", y, re.M):
        return False
    if not check:
        y = y.replace("  resources:\n    - slides/\n",
                      "  resources:\n    - slides/\n"
                      "    # the code-free Data Apps pages (build_data_apps.py), rendered on their own by publish.sh\n"
                      "    - apps/\n", 1)
        open(p, "w").write(y)
    return True


def figure_json(chart):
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


def controls(chart):
    """A short description of the chart's controls, for writing its hint."""
    layout, frames = figure_json(chart)
    out = []
    for m in layout.get("updatemenus", []):
        labels = [b.get("label", "") for b in m.get("buttons", [])]
        kind = m.get("type", "dropdown")
        if any(b.get("method") == "animate" for b in m.get("buttons", [])):
            out.append("play/pause buttons")
        else:
            out.append(f"{kind} ({len(labels)}): " + ", ".join(labels[:6]) + (" ..." if len(labels) > 6 else ""))
    for s in layout.get("sliders", []):
        steps = [st.get("label", "") for st in s.get("steps", [])]
        prefix = s.get("currentvalue", {}).get("prefix", "").strip(" =")
        out.append(f"slider '{prefix}' ({len(steps)} steps): " + ", ".join(steps[:6]) + (" ..." if len(steps) > 6 else ""))
    if layout.get("xaxis", {}).get("rangeslider", {}).get("visible"):
        out.append("rangeslider under the x axis")
    if frames:
        out.append("animation frames")
    return out or ["hover only"]


def list_apps(c, nb):
    """Print every data app with what is needed to write its entry in data_apps/chNN.json."""
    apps = find_apps(nb)
    print(f"{C.nn(c)}: {len(apps)} data apps")
    for k, (sec, chart, _) in enumerate(apps, 1):
        i = next(i for i, x in enumerate(nb.cells) if x is chart)
        heads = [x.source.split("\n")[0] for x in nb.cells[:i]
                 if x.cell_type == "markdown" and re.match(r"#{3,4} ", x.source)]
        fig = next((h for h in reversed(heads) if h.startswith("### ")), "")
        sub = heads[-1] if heads and heads[-1].startswith("#### ") else ""
        print(f"\n[{k}] section: {sec}\n    figure:  {fig}" + (f"\n    under:   {sub}" if sub else "") +
              f"\n    match:   {chart.source.splitlines()[0]!r}\n    controls: " + "; ".join(controls(chart)))


def remove(c, check):
    """No data apps: no page and no badge."""
    drop = lambda first: new_first_cell(c, first, False)  # noqa: E731
    changed = {"src": sync_src(c, check, drop), "notebook": sync_notebook(c, check, drop)}
    p = page_path(c)
    changed["page"] = os.path.exists(p)
    if changed["page"] and not check:
        os.remove(p)
    return changed


def main(argv):
    flags = [a for a in argv if a.startswith("--")]
    sel = [a for a in argv if not a.startswith("--")]
    if not sel or set(flags) - {"--check", "--list"}:
        sys.exit(__doc__)
    check, failed = "--check" in flags, False
    for n in C.parse_selection(sel):
        c = C.chapter(n)
        if not os.path.exists(C.notebook_path(c)):
            print(f"{C.nn(c)}: no notebook yet, skipped")
            continue
        nb = nbformat.read(C.notebook_path(c), as_version=4)
        if "--list" in flags:
            list_apps(c, nb)
            continue
        print(f"{C.nn(c)}:")
        if not find_apps(nb):
            print("  no data apps: no page, no badge")
            changes = remove(c, check)
        elif check and not os.path.exists(os.path.join(CONFIG_DIR, f"{C.nn(c)}.json")):
            print(f"  no data_apps/{C.nn(c)}.json yet")
            failed = True
            continue
        else:
            add = lambda first: new_first_cell(c, first)  # noqa: E731
            changes = {"page": sync_page(c, check), "src": sync_src(c, check, add),
                       "notebook": sync_notebook(c, check, add), "_quarto.yml": sync_quarto(check)}
        for k, v in changes.items():
            print(f"  {k:12s} {'would change' if check and v else 'updated' if v else 'up to date'}")
        failed |= check and any(changes.values())
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
