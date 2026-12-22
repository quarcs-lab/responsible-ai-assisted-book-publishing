#!/usr/bin/env python3
"""The lecture decks of the book: their live figures, their files and their render (issue #29).

A deck is companions/slides/chNN/slides.qmd: a Quarto reveal.js document about the ideas
of chapter NN, with no code. Its figures are the chapter's own live Plotly figures. Every
saved Plotly output inside a "### Fig. k" section of notebooks/<slug>.ipynb holds a
`Plotly.newPlot(id, data, layout, config)` call (plus `Plotly.addFrames` for animations):
the cells tagged `website` (sliders, buttons, country menus) and the plain charts of data
figures. Model widgets (ipywidgets) save no output; their `website` cell is the live version.
This module pulls that JSON out, re-themes it for the dark canvas of the deck, and gives
stage 05 every file of a deck folder:

  slides.qmd                    the source, from companions/slides/chNN/, with its tokens
                                filled: {{< book KEY >}} takes the tokens of a chapter, plus
                                title (the book) and chapter_url (the chapter page)
  _quarto.yml, site-brand.scss, title-slide.html, live-plot.html, figure-zoom.html
                                the theme and partials every deck shares, from code/assets/slides/
  plots/<plot_id>.js            window.DECK_PLOTS["<plot_id>"] = {...}
  plots/manifest.json           one row per plot (figure, title, kind, source note)
  figures/mindmap.webp          the newest companions/mindmaps/<slug>-v<K>.webp, when the deck
                                names figures/mindmap.webp (its title and Recap slides)

render() then runs `quarto render slides.qmd` on those files in a scratch folder: a pure
Pandoc render, with no kernel and no code. The site needs index.html, slides_files/, plots/
and figures/; the sources stay out of it.

Plot ids are fig<k> for the first Plotly output of "### Fig. k" and fig<k>b, fig<k>c ... for
the next ones, in notebook order; the manifest's `website` flag marks the website versions.
The .js wrapper (not .json) lets the deck load plots over file:// as well. An appendix has no
"### Fig." sections: every Plotly output is a plot, with ids plot1, plot2, ... in notebook
order and the nearest "##"/"###" heading above it as its heading.

    .venv/bin/python code/slides.py list 5    # the manifest of chapter 5, without writing anything

Ported from extract_live_figures.py of the write-slides skill of macro102 (commit 1cc99e8).
The restyle is unchanged. The paths, the notebook walk and the deck files are this book's,
and the three deck builders of macro102 appendices are left out.
"""
from __future__ import annotations

import colorsys
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import book as B  # noqa: E402
import chapters as CH  # noqa: E402

ASSETS = HERE / "assets" / "slides"
ASSET_FILES = ("_quarto.yml", "site-brand.scss", "title-slide.html", "live-plot.html", "figure-zoom.html")
MINDMAP = "figures/mindmap.webp"             # where a deck shows the mind map of its chapter
SITE_PARTS = ("index.html", "slides_files/", "plots/", "figures/")   # what the site needs of a deck
CANVAS = (15, 23, 42)          # #0f172a, the deck canvas
TEXT = "#e2e8f0"
MUTED = "#94a3b8"
GRID = "rgba(148,163,184,0.18)"
MIN_CONTRAST = 3.5             # WCAG contrast of a line or text colour against the canvas
FONT = "Inter, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif"
DECODER = json.JSONDecoder()


# ---- parsing --------------------------------------------------------------------------------
def _args_after(html, start):
    """Decode the comma-separated JSON arguments that follow position `start` (just after '(')."""
    out, i = [], start
    while True:
        while html[i] in " \t\r\n,":
            i += 1
        if html[i] == ")":
            return out
        if html[i] == "'":                     # a single-quoted JS string (e.g. addFrames' div id)
            j = html.index("'", i + 1)
            out.append(html[i + 1:j])
            i = j + 1
            continue
        value, i = DECODER.raw_decode(html, i)
        out.append(value)


def parse_plotly_html(html):
    k = html.find("Plotly.newPlot(")
    if k < 0:
        return None
    args = _args_after(html, k + len("Plotly.newPlot("))
    fig = {"data": args[1], "layout": args[2] if len(args) > 2 else {},
           "config": args[3] if len(args) > 3 else {}}
    f = html.find("Plotly.addFrames(", k)
    if f >= 0:
        fargs = _args_after(html, f + len("Plotly.addFrames("))
        fig["frames"] = fargs[1]
    return fig


# ---- colours --------------------------------------------------------------------------------
def _parse_color(s):
    s = s.strip()
    m = re.fullmatch(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", s)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)), None
    m = re.fullmatch(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)", s)
    if m:
        return tuple(int(float(m.group(i))) for i in (1, 2, 3)), (float(m.group(4)) if m.group(4) else None)
    named = {"black": (0, 0, 0), "gray": (128, 128, 128), "grey": (128, 128, 128), "dimgray": (105, 105, 105),
             "darkgray": (169, 169, 169), "navy": (0, 0, 128), "darkblue": (0, 0, 139), "darkgreen": (0, 100, 0),
             "darkred": (139, 0, 0), "white": (255, 255, 255)}
    if s.lower() in named:
        return named[s.lower()], None
    return None, None


def _lum(rgb):
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(rgb, bg=CANVAS):
    a, b = sorted((_lum(rgb), _lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def lighten(s):
    """Return a colour string readable on the dark canvas (same hue, raised lightness)."""
    rgb, alpha = _parse_color(s)
    if rgb is None or contrast(rgb) >= MIN_CONTRAST:
        return s
    h, l, sat = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    while l < 0.92:
        l = min(0.92, l + 0.04)
        new = tuple(round(c * 255) for c in colorsys.hls_to_rgb(h, l, sat))
        if contrast(new) >= MIN_CONTRAST:
            break
    if alpha is not None:
        return f"rgba({new[0]},{new[1]},{new[2]},{alpha})"
    return "#%02x%02x%02x" % new


COLOR_KEY = re.compile(r"(^|_)?color$", re.I)
SKIP_KEYS = {"paper_bgcolor", "plot_bgcolor", "bgcolor", "activebgcolor"}


def fix_colors(obj, key=None):
    """Recursively lighten every *color string (traces, annotations, shapes, menu args, frames)."""
    if isinstance(obj, dict):
        return {k: (v if k in SKIP_KEYS else fix_colors(v, k)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [fix_colors(v, key) for v in obj]
    if isinstance(obj, str) and key and (COLOR_KEY.search(key) or key in ("colorway",)):
        # fillcolor of translucent bands stays translucent; text colours are lightened too
        return lighten(obj)
    return obj


def fix_arg_layout(args):
    """Menu/slider args can set layout keys such as 'paper_bgcolor', 'yaxis.gridcolor' or a new
    list of annotations (whose small fonts get the same bump as the layout's own)."""
    for a in args if isinstance(args, list) else []:
        if isinstance(a, dict):
            for ann in a.get("annotations", []) if isinstance(a.get("annotations"), list) else []:
                if isinstance(ann, dict) and ann.get("font", {}).get("size", 12) < 15:
                    ann.setdefault("font", {})["size"] = 15
            for k in list(a):
                if k.endswith(("paper_bgcolor", "plot_bgcolor")):
                    a[k] = "rgba(0,0,0,0)"
                elif k.endswith("gridcolor"):
                    a[k] = GRID


def fix_shape(sh):
    """Shapes drawn for a white page: translucent bands (recessions, periods) become a light
    tint that shows on the dark canvas; opaque light boxes (model diagrams) become slate panels."""
    fill = sh.get("fillcolor")
    rgb, alpha = _parse_color(fill) if isinstance(fill, str) else (None, None)
    if rgb is None:
        return sh
    opacity = sh.get("opacity", 1) * (alpha if alpha is not None else 1)
    if opacity < 0.6:
        sh["fillcolor"] = "#94a3b8" if contrast(rgb) < MIN_CONTRAST else fill
        sh["opacity"] = max(sh.get("opacity", 1), 0.2)
    elif _lum(rgb) > 0.6:
        sh["fillcolor"] = "#1e293b"
    return sh


def fix_shapes(obj):
    """Apply fix_shape to every 'shapes' list, including those inside slider and menu args."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "shapes" and isinstance(v, list):
                obj[k] = [fix_shape(x) if isinstance(x, dict) else x for x in v]
            else:
                fix_shapes(v)
    elif isinstance(obj, list):
        for v in obj:
            fix_shapes(v)
    return obj


# ---- dark restyle ---------------------------------------------------------------------------
def _no_webgl(traces):
    """scattergl -> scatter: WebGL traces can draw blank inside reveal.js (scaled slides, headless
    browsers, the browser's limit on WebGL contexts), and these charts are small enough for SVG."""
    for t in traces or []:
        if isinstance(t, dict) and t.get("type") == "scattergl":
            t["type"] = "scatter"


def _drop_duplicate_traces(fig):
    """Remove a trace identical to an earlier one except for `visible`, and its entry in every
    menu or slider `visible` list. Two such bar traces stack in barmode "relative" and double
    every bar (Ch9 Fig. 4: the U.S. series twice, once for the first and once for the last menu
    entry). Figures with frames or with trace-index arguments are left alone."""
    data, lay = fig["data"], fig["layout"]
    controls = [b for m in lay.get("updatemenus", []) for b in m.get("buttons", [])] + \
               [st for s in lay.get("sliders", []) for st in s.get("steps", [])]
    if fig.get("frames") or any(len(c.get("args") or []) > 2 or len(c.get("args2") or []) > 2
                                for c in controls):
        return
    n = len(data)
    states = [[t.get("visible", True) for t in data]] + \
             [a["visible"] for c in controls for a in (c.get("args") or []) + (c.get("args2") or [])
              if isinstance(a, dict) and isinstance(a.get("visible"), list) and len(a["visible"]) == n]
    # only copies shown TOGETHER in some state are a defect; a slider's per-step copies of a
    # static line are shown one at a time and stay
    seen, twin = {}, {}                       # twin: dropped index -> the earlier copy it repeats
    for i, t in enumerate(data):
        key = json.dumps({k: v for k, v in t.items() if k != "visible"}, sort_keys=True)
        j = seen.get(key)
        if j is not None and any(s[i] is True and s[j] is True for s in states):
            twin[i] = j
        elif j is None:
            seen[key] = i
    if not twin:
        return

    def merge(vis):                           # the kept copy shows wherever either copy showed
        vis = list(vis)
        for j, i in twin.items():
            if vis[j] is True or (vis[j] == "legendonly" and vis[i] is not True):
                vis[i] = vis[j]
        return [v for k, v in enumerate(vis) if k not in twin]

    merged = merge([t.get("visible", True) for t in data])
    fig["data"] = [t for k, t in enumerate(data) if k not in twin]
    for t, v in zip(fig["data"], merged):
        t["visible"] = v
    for c in controls:
        for a in (c.get("args") or []) + (c.get("args2") or []):
            if isinstance(a, dict) and isinstance(a.get("visible"), list) and len(a["visible"]) == n:
                a["visible"] = merge(a["visible"])


def _compact_grid_titles(lay):
    """A subplot grid with stacked rows (Ch12 Fig. 21, 2×2): at the deck font the long axis titles
    run into the panels below. Drop an x title that the panel under it repeats, and cut a stacked
    panel's y title "Real interest rate, R (%)" to its symbol part "R (%)"."""
    axes = {k: v for k, v in lay.items() if re.fullmatch(r"[xy]axis\d*", k) and isinstance(v, dict)
            and not v.get("overlaying")}
    title = lambda ax: (ax.get("title") or {}).get("text") or "" if isinstance(ax.get("title"), dict) else ""
    ydom = lambda yk: tuple((axes.get(yk) or {}).get("domain") or (0, 1))
    if len({ydom(k) for k in axes if k[0] == "y"}) < 2:
        return                                          # one row: nothing is stacked
    for k, ax in axes.items():
        if k[0] == "y" and ydom(k)[1] - ydom(k)[0] < 0.5 and ", " in title(ax):
            ax["title"]["text"] = title(ax).rsplit(", ", 1)[1]
    xs = [(k, ax, tuple(ax.get("domain") or (0, 1)), ydom("yaxis" + ax.get("anchor", "y")[1:]))
          for k, ax in axes.items() if k[0] == "x"]
    for k, ax, xd, yd in xs:
        if title(ax) and any(xd2 == xd and yd2[1] <= yd[0] and title(ax2) == title(ax)
                             for k2, ax2, xd2, yd2 in xs if k2 != k):
            ax["title"]["text"] = ""                    # the panel below carries the same title


def restyle(fig):
    _drop_duplicate_traces(fig)
    _no_webgl(fig["data"])
    # hundreds of bars are a pixel or two wide, and "closest" hover needs the cursor inside a bar
    # (Ch9 Fig. 4, 561 monthly bars): hover by x instead
    if fig["layout"].get("hovermode", "closest") == "closest" and any(
            t.get("type") == "bar" and len(t.get("x") or []) > 200 for t in fig["data"]):
        fig["layout"]["hovermode"] = "x"
    for fr in fig.get("frames") or []:
        _no_webgl(fr.get("data"))
    # first lighten every colour, then set the explicit dark styling (which must not be lightened)
    lay = fix_colors(fig["layout"])
    lay.pop("template", None)          # the light plotly_white template; explicit dark styling below
    lay.pop("width", None)
    lay.pop("height", None)
    lay["autosize"] = True
    lay["paper_bgcolor"] = "rgba(0,0,0,0)"
    lay["plot_bgcolor"] = "rgba(0,0,0,0)"
    font = lay.setdefault("font", {})
    font["color"] = TEXT
    font["family"] = FONT
    font["size"] = max(font.get("size", 12), 15)
    if isinstance(lay.get("title"), dict):
        lay["title"].setdefault("font", {})["color"] = "#f1f5f9"
    lay.setdefault("hoverlabel", {}).update({"bgcolor": "#1e293b", "bordercolor": "#475569",
                                            "font": {"color": TEXT, "family": FONT}})
    legend = lay.setdefault("legend", {})
    legend["bgcolor"] = "rgba(15,23,42,0.6)"
    legend.setdefault("font", {})["color"] = TEXT
    if legend.get("orientation") == "h" and legend.get("y", 1) < 0 and \
            (lay.get("xaxis", {}).get("title") or {}).get("text"):
        # a legend under the plot: the larger deck font makes the x-axis title run into it.
        # Long legends go to the right (as in the other figures); short ones move down.
        if sum(1 for t in fig["data"] if t.get("showlegend", True) is not False) > 6:
            legend.update({"orientation": "v", "x": 1.02, "xanchor": "left", "y": 1, "yanchor": "top"})
            for sl in lay.get("sliders", []):   # the room left for the legend is no longer needed
                if sl.get("pad", {}).get("t", 0) > 80:
                    sl["pad"]["t"] = 70
        else:
            legend["y"] = min(legend["y"], -0.24)
    for k in list(lay):
        if re.fullmatch(r"[xy]axis\d*", k):
            ax = lay[k]
            ax.update({"gridcolor": GRID, "linecolor": MUTED, "zerolinecolor": "rgba(148,163,184,0.35)",
                       "tickcolor": MUTED})
            ax.setdefault("tickfont", {})["color"] = TEXT
            if isinstance(ax.get("title"), dict):
                ax["title"].setdefault("font", {})["color"] = TEXT
            ax.setdefault("showgrid", True)
            ax["automargin"] = True    # the larger deck font must not clip tick labels
            if isinstance(ax.get("rangeslider"), dict):
                ax["rangeslider"].update({"bgcolor": "rgba(148,163,184,0.10)", "bordercolor": MUTED,
                                          "borderwidth": 1})
    for k in list(lay):
        if re.fullmatch(r"geo\d*", k) and isinstance(lay[k], dict):
            # maps (Ch19 trade-balance map): without the light template plotly.js paints the
            # geo background white; use a transparent frame and slate land for missing data
            lay[k].update({"bgcolor": "rgba(0,0,0,0)", "showland": True, "landcolor": "#334155",
                           "showlakes": False, "countrycolor": MUTED, "coastlinecolor": MUTED,
                           "framecolor": MUTED})
    _compact_grid_titles(lay)
    for m in lay.get("updatemenus", []):
        # light buttons with dark text: plotly.js paints the ACTIVE button near-white (#F4FAFF,
        # not configurable), so light text on it would vanish
        m.update({"bgcolor": "#cbd5e1", "bordercolor": "#94a3b8"})
        m.setdefault("font", {})["color"] = "#0f172a"
        # a button repeating an earlier one (same label and action) is a duplicate menu entry
        # (e.g. "United States" first and last in Ch9 Fig. 4): keep the first
        seen, kept = set(), []
        for i, b in enumerate(m.get("buttons", [])):
            key = json.dumps([b.get("label"), b.get("method"), b.get("args")], sort_keys=True)
            if key in seen and i != m.get("active", 0):
                continue
            seen.add(key)
            kept.append(b)
        if "buttons" in m:
            m["buttons"] = kept
        for b in m.get("buttons", []):
            fix_arg_layout(b.get("args"))
            fix_arg_layout(b.get("args2"))
    for s in lay.get("sliders", []):
        s.update({"bgcolor": "#334155", "activebgcolor": "#38bdf8", "bordercolor": "#475569",
                  "tickcolor": MUTED})
        s.setdefault("font", {})["color"] = TEXT
        s.setdefault("currentvalue", {}).setdefault("font", {})["color"] = TEXT
        for st in s.get("steps", []):
            fix_arg_layout(st.get("args"))
    for a in lay.get("annotations", []):
        a.setdefault("font", {}).setdefault("color", TEXT)
        if a["font"].get("size", 12) < 15:
            a["font"]["size"] = 15                    # readable on a projected slide
        if a.get("bgcolor") and _parse_color(a["bgcolor"])[0] and _lum(_parse_color(a["bgcolor"])[0]) > 0.5:
            a["bgcolor"] = "rgba(30,41,59,0.85)"      # white label boxes become slate boxes
    fig["data"] = fix_colors(fig["data"])
    for t in fig["data"]:
        # an opaque light area fill (Ch20 Fig. 7: the trilemma triangle, fill "toself") hides the
        # light labels drawn on it: make it a slate panel, as fix_shape does for light boxes
        rgb, alpha = _parse_color(t.get("fillcolor")) if isinstance(t.get("fillcolor"), str) else (None, None)
        if t.get("fill") not in (None, "none") and rgb and (alpha is None or alpha >= 0.6) \
                and t.get("opacity", 1) >= 0.6 and _lum(rgb) > 0.6:
            t["fillcolor"] = "#1e293b"
    fig["layout"] = fix_shapes(lay)
    if "frames" in fig:
        fig["frames"] = fix_shapes(fix_colors(fig["frames"]))
    cfg = fig.setdefault("config", {})
    cfg.update({"responsive": True, "displaylogo": False})
    cfg.setdefault("modeBarButtonsToRemove", ["lasso2d", "select2d"])
    return fig


# ---- notebook walk --------------------------------------------------------------------------
def collect(notebook: Path, appendix: bool = False) -> list[dict]:
    """One row per live figure of an executed notebook, in notebook order (the "_fig" key holds the
    figure itself)."""
    nb = json.loads(notebook.read_text(encoding="utf-8"))
    rows, fig_no, heading, count, notes = [], None, None, {}, {}
    text = lambda v: "".join(v) if isinstance(v, list) else (v or "")
    for i, cell in enumerate(nb["cells"]):
        source = text(cell.get("source"))
        if cell["cell_type"] == "markdown":
            m = re.search(r"^### Fig\. (\d+): (.+)$", source, re.M)
            if m:
                fig_no, heading = int(m.group(1)), m.group(2).strip()
            elif appendix and (h := re.findall(r"^#{2,4} (.+)$", source, re.M)):
                heading = h[-1].strip()           # appendix: the nearest heading names the plot
            if fig_no is not None and source.lstrip().startswith("**Source"):
                notes.setdefault(fig_no, []).append((i, source.strip()))
            continue
        website = "website" in cell.get("metadata", {}).get("tags", [])
        html = next((text(o["data"]["text/html"]) for o in cell.get("outputs", [])
                     if "text/html" in o.get("data", {})), None)
        fig = parse_plotly_html(html) if html else None
        if appendix and fig is not None:
            fig_no = len(rows) + 1                # appendix: plot1, plot2, ... in notebook order
        if fig is None or fig_no is None:
            continue
        n = count.get(fig_no, 0)
        count[fig_no] = n + 1
        pid = f"plot{fig_no}" if appendix else f"fig{fig_no}" + ("" if n == 0 else "bcdefghij"[n - 1])
        title_m = re.search(r"^# @title (.+)$", source, re.M)
        rows.append({"id": pid, "fig": fig_no, "heading": heading, "cell": i, "website": website,
                     "cell_title": title_m.group(1).strip() if title_m else "",
                     "plot_title": (fig["layout"].get("title") or {}).get("text", "")
                     if isinstance(fig["layout"].get("title"), dict) else "",
                     "has_slider": bool(fig["layout"].get("sliders")),
                     "has_menu": bool(fig["layout"].get("updatemenus")),
                     "has_frames": "frames" in fig,
                     "source_note": None, "_fig": fig})
    for r in rows:
        # a plot's note is the nearest source note after it in its "### Fig." section, else the
        # nearest one before it (model sections put the note under the Colab widget, above the plot)
        cands = notes.get(r["fig"], [])
        after = [n for j, n in cands if j > r["cell"]]
        before = [n for j, n in cands if j < r["cell"]]
        r["source_note"] = after[0] if after else (before[-1] if before else None)
        note = r["source_note"] or ""
        r["kind"] = "model" if "Adapted from" in note else "data"
    return rows


def manifest(rows: list[dict]) -> list[dict]:
    return [{k: v for k, v in r.items() if k != "_fig"} for r in rows]


def plot_files(rows: list[dict]) -> dict[str, bytes]:
    """plots/<id>.js for every row, restyled for the deck, and plots/manifest.json."""
    out = {}
    for r in rows:
        body = json.dumps(restyle(json.loads(json.dumps(r["_fig"]))), separators=(",", ":"), ensure_ascii=False)
        out[f"plots/{r['id']}.js"] = ("window.DECK_PLOTS = window.DECK_PLOTS || {};\n"
                                      f'window.DECK_PLOTS["{r["id"]}"] = {body};\n').encode("utf-8")
    out["plots/manifest.json"] = (json.dumps(manifest(rows), indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    return out


# ---- decks ----------------------------------------------------------------------------------
def deck_path(root: Path, nn: str) -> Path:
    return root / "companions" / "slides" / nn / "slides.qmd"


def decks(root: Path) -> list[Path]:
    """Every companions/slides/<folder>/slides.qmd, in name order."""
    folder = root / "companions" / "slides"
    return sorted(folder.glob("*/slides.qmd")) if folder.is_dir() else []


def site_folder(nn: str) -> str:
    """The folder of a deck in the site, without its trailing slash: slides/ch05."""
    return CH.SLIDES_PAGE.format(nn=nn).rstrip("/")


def chapter_slug(book: B.Book, nn: str) -> str | None:
    """The entry of the table of contents whose folder name is nn (ch05, appA), if any."""
    return next((s for s in book.slugs() if CH.nn(s) == nn), None)


def mindmap(root: Path, slug: str) -> Path | None:
    """The newest mind map of a chapter: companions/mindmaps/<slug>-v<K>.webp with the highest K."""
    found = []
    for path in (root / "companions" / "mindmaps").glob(f"{slug}-v*.webp"):
        m = re.fullmatch(re.escape(slug) + r"-v(\d+)\.webp", path.name)
        if m:
            found.append((int(m.group(1)), path))
    return max(found)[1] if found else None


def front_matter(text: str) -> dict:
    """The YAML front matter of a deck; {} when there is none."""
    import yaml
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    data = yaml.safe_load(m.group(1)) if m else None
    return data if isinstance(data, dict) else {}


PLOT_REF = re.compile(r'data-fig="([^"]+)"|src="plots/([^"]+)\.js"')


def tokens(book: B.Book, slug: str) -> dict[str, str]:
    """The {{< book KEY >}} tokens a deck may use: those of its chapter (code/chapters.py), the
    title of the book and the address of the chapter page (as code/ai_layer.py writes it)."""
    values = CH.tokens(book, slug)
    values["title"] = book.title
    values["chapter_url"] = f"{book.site.url.rstrip('/')}/notebooks/{slug}.html"
    return values


def problems(root: Path, book: B.Book, path: Path) -> list[str]:
    """What stops a deck from being built: its folder names no entry of the table of contents, its
    notebook is missing, it draws a plot its notebook does not hold, it shows a mind map that
    does not exist, or it uses a token a deck does not have."""
    nn = path.parent.name
    slug = chapter_slug(book, nn)
    if slug is None:
        return [f"{nn} is not a chapter or appendix of book.yml"]
    text = path.read_text(encoding="utf-8")
    out = []
    try:
        meta = front_matter(text)
    except Exception as exc:                  # a YAML error names its own line
        return [f"the front matter of the deck is not valid YAML: {exc}"]
    notebook = CH.notebook(root, slug)
    if not notebook.is_file():
        return [f"there is no executed notebook {notebook.relative_to(root)} to take its figures from"]
    ids = {r["id"] for r in collect(notebook, appendix=nn.startswith("app"))}
    for m in PLOT_REF.finditer(text):
        pid = m.group(1) or m.group(2)
        if pid not in ids:
            out.append(f"it draws the plot {pid}, which {notebook.name} does not hold "
                       f"(its plots: {', '.join(sorted(ids)) or 'none'})")
    if (meta.get("visual-summary") == MINDMAP or MINDMAP in text) and mindmap(root, slug) is None:
        out.append(f"it shows {MINDMAP}, but there is no companions/mindmaps/{slug}-v<K>.webp")
    known = tokens(book, slug)
    for name in CH.fill(text, known)[1]:
        out.append(f"it uses the token {name}, which a deck does not have "
                   f"(a deck has: {', '.join(sorted(known))})")
    return list(dict.fromkeys(out))


def files(root: Path, book: B.Book, path: Path) -> dict[str, bytes]:
    """Every file of a deck folder before the render, by its path in the folder; the tokens of
    slides.qmd are filled."""
    nn = path.parent.name
    slug = chapter_slug(book, nn)
    text = path.read_text(encoding="utf-8")
    out = {"slides.qmd": CH.fill(text, tokens(book, slug))[0].encode("utf-8")}
    out.update({name: (ASSETS / name).read_bytes() for name in ASSET_FILES})
    out.update(plot_files(collect(CH.notebook(root, slug), appendix=nn.startswith("app"))))
    image = mindmap(root, slug)
    if image is not None and MINDMAP in text:
        out[MINDMAP] = image.read_bytes()
    return out


def render(deck: dict[str, bytes], quarto: str) -> dict[str, bytes]:
    """Render the files of a deck folder with Quarto in a scratch folder and return what the site
    needs of it (SITE_PARTS), by its path in the folder."""
    with tempfile.TemporaryDirectory(prefix="deck-") as tmp:
        work = Path(tmp)
        for rel, data in deck.items():
            (work / rel).parent.mkdir(parents=True, exist_ok=True)
            (work / rel).write_bytes(data)
        done = subprocess.run([quarto, "render", "slides.qmd"], cwd=work, capture_output=True, text=True)
        if done.returncode != 0 or not (work / "index.html").is_file():
            raise RuntimeError("quarto render failed:\n" + (done.stderr or done.stdout)[-3000:])
        return {p.relative_to(work).as_posix(): p.read_bytes() for p in sorted(work.rglob("*"))
                if p.is_file() and p.relative_to(work).as_posix().startswith(SITE_PARTS)}


def quarto_binary() -> str | None:
    return shutil.which("quarto")


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "list":
        print("usage: slides.py list <chapter number or folder name: 5, ch05, A, appA>", file=sys.stderr)
        return 2
    book = CH.load()
    arg = argv[1]
    nn = f"ch{int(arg):02d}" if arg.isdigit() else (f"app{arg}" if re.fullmatch(r"[A-Z]", arg) else arg)
    slug = chapter_slug(book, nn)
    if slug is None:
        print(f"slides: book.yml has no chapter or appendix {arg!r}", file=sys.stderr)
        return 1
    print(json.dumps(manifest(collect(CH.notebook(CH.ROOT, slug), appendix=nn.startswith("app"))),
                     indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
