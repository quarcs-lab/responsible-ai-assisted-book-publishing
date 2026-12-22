#!/usr/bin/env python3
"""Extract a chapter's live Plotly figures from its executed notebook and restyle them for the deck.

usage: extract_live_figures.py N|A|B|C|E|F|G|J-Z [--list]   (Appendices D, H, I: build_app{d,h,i}_deck.py)

Every saved Plotly output inside a "### Fig. k" section of macro102-site/notebooks/chNN-*.ipynb
holds a `Plotly.newPlot(id, data, layout, config)` call (plus `Plotly.addFrames` for animations):
the cells tagged `website` (sliders, buttons, country menus) and the plain charts of data figures.
Model widgets (ipywidgets) save no output; their `website` cell is the live version.
This script pulls that JSON out, re-themes it for the dark deck canvas and writes

  macro102-site/slides/chNN/plots/<plot_id>.js   window.DECK_PLOTS["<plot_id>"] = {...}
  macro102-site/slides/chNN/plots/manifest.json  one row per plot (figure, title, kind, source note)

Plot ids are fig<k> for the first Plotly output of "### Fig. k" and fig<k>b, fig<k>c ... for
the next ones, in notebook order; the manifest's `website` flag marks the website versions. The .js wrapper (not .json) lets the deck load plots over file:// as well.
Appendices (A, B, C; notebooks/appX-*.ipynb, decks in slides/appX/) have no "### Fig." sections:
every Plotly output is a plot, with ids plot1, plot2, ... in notebook order and the nearest
"##"/"###" heading above it as its heading.
--list prints the manifest without writing anything.
Appendix H has no Plotly outputs (its charts are matplotlib images): build_apph_deck.py makes its deck
figures, and this script refuses "H" so that it never overwrites that manifest with an empty one.
"""
import colorsys
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, ".claude", "skills", "write-notebook", "scripts"))
import nbcommon as C  # noqa: E402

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
def collect(c):
    import nbformat
    nb = nbformat.read(C.notebook_path(c), as_version=4)
    rows, fig_no, heading, count, notes = [], None, None, {}, {}
    for i, cell in enumerate(nb.cells):
        if cell.cell_type == "markdown":
            m = re.search(r"^### Fig\. (\d+): (.+)$", cell.source, re.M)
            if m:
                fig_no, heading = int(m.group(1)), m.group(2).strip()
            elif c.get("appendix") and (h := re.findall(r"^#{2,4} (.+)$", cell.source, re.M)):
                heading = h[-1].strip()           # appendix: the nearest heading names the plot
            if fig_no is not None and cell.source.lstrip().startswith("**Source"):
                notes.setdefault(fig_no, []).append((i, cell.source.strip()))
            continue
        website = "website" in cell.metadata.get("tags", [])
        html = next(("".join(o["data"]["text/html"]) if isinstance(o["data"]["text/html"], list)
                     else o["data"]["text/html"]
                     for o in cell.get("outputs", []) if "text/html" in o.get("data", {})), None)
        fig = parse_plotly_html(html) if html else None
        if c.get("appendix") and fig is not None:
            fig_no = len(rows) + 1                # appendix: plot1, plot2, ... in notebook order
        if fig is None or fig_no is None:
            if website:
                print(f"  skip cell {i}: no Plotly figure or no '### Fig.' heading above it")
            continue
        n = count.get(fig_no, 0)
        count[fig_no] = n + 1
        pid = f"plot{fig_no}" if c.get("appendix") else f"fig{fig_no}" + ("" if n == 0 else "bcdefghij"[n - 1])
        title_m = re.search(r"^# @title (.+)$", cell.source, re.M)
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


def main(argv):
    if argv and argv[0].upper() == "H":
        sys.exit("Appendix H has no Plotly outputs: run scripts/build_apph_deck.py charts|plots instead")
    if not argv or not re.fullmatch(r"\d+|[A-CE-GJ-Za-ce-gj-z]", argv[0]):   # D, H, I have their own deck builders
        sys.exit(__doc__)
    c = C.target(argv[0])
    rows = collect(c)
    out = os.path.join(C.site_root(), "slides", C.nn(c), "plots")
    manifest = [{k: v for k, v in r.items() if k != "_fig"} for r in rows]
    if "--list" in argv:
        print(json.dumps(manifest, indent=1, ensure_ascii=False))
        return
    os.makedirs(out, exist_ok=True)
    for r in rows:
        fig = restyle(r["_fig"])
        body = json.dumps(fig, separators=(",", ":"), ensure_ascii=False)
        with open(os.path.join(out, r["id"] + ".js"), "w", encoding="utf-8") as f:
            f.write("window.DECK_PLOTS = window.DECK_PLOTS || {};\n")
            f.write(f'window.DECK_PLOTS["{r["id"]}"] = {body};\n')
        print(f"  {r['id']:7s} {r['kind']:5s} {'web ' if r['website'] else 'plain'} slider={r['has_slider']!s:5s} menu={r['has_menu']!s:5s} "
              f"{len(body) // 1024:5d} KB  {r['heading']}")
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"wrote {len(rows)} plots + manifest.json to {out}")


if __name__ == "__main__":
    main(sys.argv[1:])
