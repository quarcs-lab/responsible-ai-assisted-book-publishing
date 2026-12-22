// smoke-test.js — verifies a Quarto-rendered macro lecture deck WITHOUT a browser.
//
// Usage, from the root of the book, after stage 05 has rendered the deck:
//   BASE="$PWD/build/companions/slides/chNN" node code/tools/deck_checks/smoke-test.js
//
// Stage 05 renders the deck with `quarto render slides.qmd` to index.html + slides_files/
// (non-embedded, because the chalkboard plugin requires external assets) and keeps the
// source out of the folder the site publishes (code/slides.py). This script
// static-parses the rendered files and asserts structural invariants. Exits 0 on
// success, 1 on any failure, printing a [✓]/[✗] line per assertion.

const fs = require("fs");
const path = require("path");

const BASE = process.env.BASE;
if (!BASE) { console.error("smoke-test.js: BASE env variable required"); process.exit(2); }
// appendix decks (slides/appA..appI) are technical: they may show code, run longer (appH: 181 slides) and use up to 6 acts
const APPENDIX = /[\/]app[A-Z][\/]?$/.test(BASE);

function read(name) {
  try { return fs.readFileSync(path.join(BASE, name), "utf8"); }
  catch (e) { return null; }
}

// HTML comments are dropped first: live-plot.html documents its own markup in a comment.
const raw = read("index.html");
const html = raw === null ? null : raw.replace(/<!--[\s\S]*?-->/g, "");
const results = [];
function check(name, cond, detail) { results.push({ name, ok: !!cond, detail: detail || "" }); }

// 0. expected bundle files
check("index.html exists", html !== null);
check("slides_files/ assets dir exists", fs.existsSync(path.join(BASE, "slides_files")));
check("the source stays out of the site (no slides.qmd)", !fs.existsSync(path.join(BASE, "slides.qmd")));
check("plots/manifest.json present", fs.existsSync(path.join(BASE, "plots", "manifest.json")));

if (html !== null) {
  // 1. reveal structure
  check("reveal structure present (.reveal + .slides)",
        /class="reveal"/.test(html) && /class="slides"/.test(html));

  // 2. title slide = the mind map only (full-bleed background), reused by the Recap slide
  const bgImgs = [...html.matchAll(/data-background-image="([^"]+)"/g)].map(m => m[1]);
  const mindmap = bgImgs.find(p => /mindmap/i.test(p));
  check("title slide is the mind map (full-bleed background)",
        /class="[^"]*title-visual-summary/.test(html) && !!mindmap, mindmap || "no mindmap background");
  const mmRefs = bgImgs.filter(p => p === mindmap).length;
  check("Recap slide reuses the mind map", mmRefs >= 2 && /class="[^"]*\brecap\b/.test(html),
        `${mmRefs} mind-map background(s)`);
  check("no byline on the title slide", !/<p class="(author|institute)"/.test(html));

  // 3. core Quarto-revealjs features wired in
  check("chalkboard enabled", /chalkboard/i.test(html));
  check("menu plugin enabled", /menu/i.test(html));
  const notes = (html.match(/<aside class="notes"/g) || []).length;
  check("speaker notes present (≥ 1 per 2 slides)", notes >= 10, `${notes} notes`);
  check("figure click-to-zoom lightbox wired in", /figZoomOverlay/.test(html));
  check("live-plot loader wired in", /DECK_PLOTS/.test(html) && /plotly-2\.35\.2/.test(html));

  // 3b. math engine sanity (MathJax, not raw KaTeX). Runtime rendering is math-check.cjs.
  const mathSpans = (html.match(/class="math (inline|display)"/g) || []).length;
  if (mathSpans > 0) {
    check("math: MathJax engine referenced",
          /mathjax|tex-chtml|MathJax\.js/i.test(html), `${mathSpans} math span(s)`);
    check("math: spans use MathJax \\(…\\) delimiters, not raw \\command",
          !/class="math (inline|display)">\\[a-zA-Z]/.test(html));
  }

  // 3c. NO code: the decks teach concepts, not Python (appendix decks may teach code)
  const codeBlocks = (html.match(/<pre[^>]*class="[^"]*sourceCode/g) || []).length;
  if (!APPENDIX) check("no code blocks", codeBlocks === 0, `${codeBlocks} code block(s)`);

  // 4. live figures: every div resolves to a plots/<id>.js that the page loads, and every
  //    live-figure slide carries a tiny source line
  const figs = [...html.matchAll(/class="live-plot[^"]*"[^>]*data-fig="([^"]+)"/g)].map(m => m[1]);
  check("≥ 1 live figure", figs.length >= 1, `${figs.length} live plot(s): ${[...new Set(figs)].join(", ")}`);
  const missingJs = [...new Set(figs)].filter(id =>
    !fs.existsSync(path.join(BASE, "plots", id + ".js")) || !html.includes(`src="plots/${id}.js"`));
  check("every live plot's plots/<id>.js exists and is loaded", missingJs.length === 0,
        missingJs.length ? "missing: " + missingJs.join(", ") : "");
  const figSlides = html.split(/<section/).filter(s => /class="live-plot/.test(s));
  const noSource = figSlides.filter(s => !/class="source-line"/.test(s)).length;
  check("every live-figure slide has a source line", noSource === 0, `${noSource} without`);

  // 4b. question slides hold only the question: no preview of the next chart (user decision)
  const visible = html.replace(/<aside class="notes"[\s\S]*?<\/aside>/g, "");   // notes may mention charts
  const previews = (visible.match(/class="question-hint"|[Oo]n the next chart|[Nn]ext chart:/g) || []).length;
  check("no chart previews on question slides", previews === 0, `${previews} found`);

  // 5. structure: 3 act dividers, a Sources slide, a sane slide count
  const dividers = (html.match(/class="[^"]*\bdivider\b/g) || []).length;
  if (APPENDIX) check("3 to 6 act dividers (appendix)", dividers >= 3 && dividers <= 6, `${dividers} found`);
  else check("3 act dividers", dividers === 3, `${dividers} found`);
  check("Sources slide present", /class="[^"]*\bsources\b/.test(html));
  const secs = (html.match(/<section/g) || []).length;
  const maxSecs = APPENDIX ? 190 : 90;   // <section> tags: slides + one wrapper per act stack (appH: 181 + 5)
  check(`slide count in 15..${maxSecs} (scales with the chapter)`, secs >= 15 && secs <= maxSecs, `${secs} <section> tags`);

  // 6. local paths exist on disk (figures/, plots/)
  const refs = [
    ...[...html.matchAll(/<img[^>]+src="((?:figures|plots)\/[^"]+)"/g)].map(m => m[1]),
    ...bgImgs.filter(p => !/^https?:/.test(p)),
  ];
  const missing = refs.filter(r => !fs.existsSync(path.resolve(BASE, r)));
  check("every local figures/ path exists on disk", missing.length === 0,
        refs.length ? `${refs.length - missing.length}/${refs.length} resolve` +
          (missing.length ? `; missing: ${missing.join(", ")}` : "") : "none referenced");

  // 7. no leaked template markers
  check("no leaked {{ }} substitution markers", !/\{\{[A-Z_]+\}\}/.test(html));
  check("no unfilled {{< book >}} token", !/\{\{(?:<|&lt;)\s*book\b/.test(html));
}

let failed = 0;
for (const r of results) {
  console.log(`${r.ok ? "[✓]" : "[✗]"} ${r.name}${r.detail ? "  (" + r.detail + ")" : ""}`);
  if (!r.ok) failed++;
}
console.log(`\n${results.length - failed} of ${results.length} checks passed`);
process.exit(failed === 0 ? 0 : 1);
