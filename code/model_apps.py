#!/usr/bin/env python3
"""build_model_apps.py — a code-free "Model Apps" page per chapter, and its badge in the chapter.

usage: .venv/bin/python -I build_model_apps.py <chapters: 5 | 3-7 | 2,4,7-9 | all> [--list | --check]

--list   print each model app the chapter has (section, figure heading, the code line to use as "match",
         its controls), the data charts that could be hybrids, and the Model overview's tagged
         equations, to write model_apps/chNN.json from. Writes nothing.
--check  report what would change (exit 1 if anything is out of date or the config is missing).

Reads the executed notebook macro102-site/notebooks/chNN-*.ipynb and writes
macro102-site/apps/chNN-model-apps.ipynb, a page that holds, for every model app of the chapter:

  ## <chapter section>                      <- the chapter's own section headings, in order
  ### <title>                               <- from model_apps/chNN.json
  <one-line hint>                          <- from model_apps/chNN.json
  $$ <equation> $$ ... (where ...)         <- from model_apps/chNN.json (no tag numbers)
  <the saved interactive chart>            <- the website version, its code hidden
  **Takeaway.** ...                        <- from model_apps/chNN.json
  **Source.** ...                          <- the chapter's note (its first paragraph), verbatim

A chart's note is the first markdown cell after it (skipping the code cells right after it, such as a
second chart or a key-numbers cell, which share the note; the same walk as build_data_apps.find_apps). A model app is a chart whose note is "**Source.**" but not "**Source.** Data: ..." (the
adapted model figures and our own illustrative models); each must match exactly one entry of
model_apps/chNN.json (a substring of its code). A data chart (a "**Sources.**" or "**Source.** Data:"
note) is on the page only when an entry matches it: a hybrid, a data chart whose slider moves a model
parameter. Every entry must match exactly one chart. A chapter with no config and no model charts gets
no page and no badge (a stale page or badge is removed).

It also puts the "Open Model Apps" badge after the Data Apps badge (or the other badges) in the first
cell of src/chNN-*.qmd and of the notebook, with write-data-apps' helpers, and the page links to the
chapter's Data Apps page when write-data-apps has a config for it. Rendering is the Data Apps pages':
publish.sh renders apps/*.ipynb on their own, and _quarto.yml lists apps/ as a resource.
"""
import json
import os
import re
import sys

import nbformat
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
CONFIG_DIR = os.path.join(SKILL_DIR, "model_apps")
sys.path.insert(0, os.path.join(SKILL_DIR, "..", "write-data-apps", "scripts"))
import build_data_apps as D  # noqa: E402

C = D.C
BADGE_ALT = "Open Model Apps"  # one of D.APPS_BADGES
BADGE_IMG = "https://img.shields.io/badge/Open-Model_Apps-e67e22?logo=plotly&logoColor=white"
# slider labels of data charts that pick a period, a place or a view, not a model parameter
NOT_A_PARAMETER = re.compile(r"year|period|countr|date|decade|region|group|episode|crash|recession|since|"
                             r"measure|forecast|deaths|averages|^data$", re.I)


def page_url(c):
    return C.SITE["pages_url"].rstrip("/") + f"/apps/{C.nn(c)}-model-apps.html"


def page_path(c):
    return os.path.join(C.site_root(), "apps", f"{C.nn(c)}-model-apps.ipynb")


def config_path(c):
    return os.path.join(CONFIG_DIR, f"{C.nn(c)}.json")


def has_chart(x):
    return x.cell_type == "code" and any("plotly" in "".join(o.get("data", {}).get("text/html", ""))
                                         for o in x.get("outputs", []))


def find_charts(nb):
    """(section heading, chart cell, note cell, kind) for every chart with a note, in chapter order;
    kind is "model" or "data"."""
    charts, section = [], None
    for i, x in enumerate(nb.cells):
        if x.cell_type == "markdown" and x.source.startswith("## "):
            section = x.source.split("\n")[0][3:].strip()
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


def check_entry(c, e):
    where = f"model_apps/{C.nn(c)}.json, entry {e.get('match')!r}"
    for k in ("match", "title", "hint", "takeaway"):
        if not isinstance(e.get(k), str) or not e[k].strip():
            C.die(f"{where}: '{k}' must be a non-empty string")
    eqs = e.get("equations")
    if not isinstance(eqs, list) or not eqs or not all(isinstance(q, str) and q.strip() for q in eqs):
        C.die(f"{where}: 'equations' must be a list of one or more LaTeX strings")
    if any("\\tag" in q or "$$" in q for q in eqs):
        C.die(f"{where}: equations carry no \\tag and no $$ (the page adds the $$)")
    extra = set(e) - {"match", "title", "hint", "equations", "where", "takeaway"}
    if extra:
        C.die(f"{where}: unknown keys {sorted(extra)}")


def build_page(c, nb, config):
    entries = config["apps"]
    for e in entries:
        check_entry(c, e)
    used = set()
    cells = []
    what = "Appendix" if c.get("appendix") else "Chapter"
    chapter_page = "../notebooks/" + os.path.basename(C.notebook_path(c)).replace(".ipynb", ".html")
    front = {"title": f"{what} {c['num']} Model Apps", "subtitle": c["title"], "echo": False,
             "execute": {"enabled": False}, "format": {"html": D.book_format()}}
    cells.append(nbformat.v4.new_raw_cell(
        "---\n" + yaml.safe_dump(front, sort_keys=False, allow_unicode=True, width=200) + "---"))
    cells.append(nbformat.v4.new_markdown_cell(
        f"Explore the models of {what} {c['num']} without any code. Every chart below is live: move its slider "
        "to change one part of the model and watch the curves respond, and hover over a line to read its values."
        f"\n\n[← Back to {what} {c['num']}: {c['title']}]({chapter_page})" +
        (f"\n\nSee also: [{what} {c['num']} Data Apps]({C.nn(c)}-data-apps.html), the chapter's data without code."
         if os.path.exists(os.path.join(D.CONFIG_DIR, f"{C.nn(c)}.json")) else "")))
    section, n = None, 0
    for sec, chart, note, kind in find_charts(nb):
        hits = [k for k, e in enumerate(entries) if e["match"] in chart.source]
        if kind == "data" and not hits:
            continue
        if len(hits) != 1:
            C.die(f"the {kind} chart starting {chart.source.splitlines()[0]!r} matches {len(hits)} entries of "
                  f"model_apps/{C.nn(c)}.json (it must match exactly one)")
        if hits[0] in used:
            C.die(f"entry {entries[hits[0]]['match']!r} of model_apps/{C.nn(c)}.json matches more than one chart; "
                  f"make it longer")
        e = entries[hits[0]]
        used.add(hits[0])
        n += 1
        if sec != section:
            section = sec
            cells.append(nbformat.v4.new_markdown_cell(f"## {sec}"))
        model = "\n\n".join(f"$$\n{q.strip()}\n$$" for q in e["equations"])
        if e.get("where"):
            model += f"\n\n{e['where'].strip()}"
        cells.append(nbformat.v4.new_markdown_cell(f"### {e['title']}\n\n*{e['hint']}*\n\n{model}"))
        cell = nbformat.v4.new_code_cell(f"#| echo: false\n# Model app: {e['title']}")
        cell.outputs = chart.outputs
        cells.append(cell)
        cells.append(nbformat.v4.new_markdown_cell(f"**Takeaway.** {e['takeaway'].strip()}"))
        # the page shows no tag numbers: an "equation (n)" in the note links to the chapter's Model overview
        cells.append(nbformat.v4.new_markdown_cell(re.sub(
            r"\bequation \((\d+)\)", rf"[equation (\1)]({chapter_page}#model-overview) of the chapter", D.note_text(note))))
    unused = [entries[k]["match"] for k in range(len(entries)) if k not in used]
    if unused:
        C.die(f"entries of model_apps/{C.nn(c)}.json match no chart: {unused}")
    for k, x in enumerate(cells):
        x.id = f"cell-{k:03d}"                   # fixed ids, so a rebuild changes nothing
    page = nbformat.v4.new_notebook(cells=cells, metadata=nb.metadata)
    return page, n


def sync_page(c, check):
    if not os.path.exists(config_path(c)):
        C.die(f"no model_apps/{C.nn(c)}.json (the title, hint, equations and takeaway of each model app); "
              f"run with --list and write it first")
    page, n = build_page(c, nbformat.read(C.notebook_path(c), as_version=4), json.load(open(config_path(c))))
    p = page_path(c)
    new = nbformat.writes(page) + "\n"
    old = open(p).read() if os.path.exists(p) else None
    print(f"  {n} model apps")
    if new == old:
        return False
    if not check:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(new)
    return True


def new_first_cell(c, first, keep=True):
    """The first cell with the Model Apps badge (keep=False: without it)."""
    return D.set_apps_badge(c, first, BADGE_ALT, f"[![{BADGE_ALT}]({BADGE_IMG})]({page_url(c)})" if keep else None)


def heading_of(nb, chart):
    """The figure heading (###) above a chart and the #### sub-heading it sits under, if any."""
    i = next(i for i, x in enumerate(nb.cells) if x is chart)
    heads = [x.source.split("\n")[0] for x in nb.cells[:i]
             if x.cell_type == "markdown" and re.match(r"#{3,4} ", x.source)]
    fig = next((h for h in reversed(heads) if h.startswith("### ")), "")
    sub = heads[-1] if heads and heads[-1].startswith("#### ") else ""
    return fig, sub


def tagged_equations(nb):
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


def list_apps(c, nb):
    """Print what is needed to write model_apps/chNN.json."""
    charts = find_charts(nb)
    models = [x for x in charts if x[3] == "model"]
    print(f"{C.nn(c)}: {len(models)} model apps")
    for k, (sec, chart, note, _) in enumerate(models, 1):
        fig, sub = heading_of(nb, chart)
        print(f"\n[{k}] section: {sec}\n    figure:  {fig}" + (f"\n    under:   {sub}" if sub else "") +
              f"\n    match:   {chart.source.splitlines()[0]!r}\n    note:    {note.source[:70]!r}"
              f"\n    controls: " + "; ".join(D.controls(chart)))
    hybrids = []
    for sec, chart, note, kind in charts:
        if kind != "data":
            continue
        layout, _ = D.figure_json(chart)
        labels = [s.get("currentvalue", {}).get("prefix", "").strip(" =:") for s in layout.get("sliders", [])]
        if any(l and not NOT_A_PARAMETER.search(l) for l in labels):
            hybrids.append((sec, chart))
    print(f"\nhybrid candidates (data charts with a slider that may be a model parameter): {len(hybrids)}")
    for sec, chart in hybrids:
        fig, sub = heading_of(nb, chart)
        print(f"\n[h] section: {sec}\n    figure:  {fig}" + (f"\n    under:   {sub}" if sub else "") +
              f"\n    match:   {chart.source.splitlines()[0]!r}\n    controls: " + "; ".join(D.controls(chart)))
    eqs = tagged_equations(nb)
    print(f"\nModel overview equations with a tag: {len(eqs)}")
    for tag, q in eqs:
        print(f"  ({tag}) {q}")


def remove(c, check):
    """No model apps: no page and no badge."""
    drop = lambda first: new_first_cell(c, first, False)  # noqa: E731
    changed = {"src": D.sync_src(c, check, drop), "notebook": D.sync_notebook(c, check, drop)}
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
        if not os.path.exists(config_path(c)):
            if any(kind == "model" for *_, kind in find_charts(nb)):
                print(f"  no model_apps/{C.nn(c)}.json yet")
                failed = True
                continue
            print("  no model apps: no page, no badge")
            changes = remove(c, check)
        else:
            add = lambda first: new_first_cell(c, first)  # noqa: E731
            changes = {"page": sync_page(c, check), "src": D.sync_src(c, check, add),
                       "notebook": D.sync_notebook(c, check, add), "_quarto.yml": D.sync_quarto(check)}
        for k, v in changes.items():
            print(f"  {k:12s} {'would change' if check and v else 'updated' if v else 'up to date'}")
        failed |= check and any(changes.values())
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
