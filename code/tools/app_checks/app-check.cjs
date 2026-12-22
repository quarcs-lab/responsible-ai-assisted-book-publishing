// app-check.cjs — check one rendered app page in a browser, as a reader meets it on the site.
//
// Usage:  node app-check.cjs <rendered site folder> <page> <apps> <screenshot folder> [width]
//   e.g.  node code/tools/app_checks/app-check.cjs build/site/_site apps/ch05-model-apps.html 10 /tmp/shots 390
//
// It serves the rendered site over HTTP on a free local port, because a Quarto page loads its
// scripts as modules, which a browser refuses from file://. Then it checks that:
//   1. the page draws as many charts as its configuration has apps;
//   2. every control the site puts above a chart (a slider, a menu, a group of buttons; see
//      site/_includes/plotly-controls.html) changes that chart when a reader moves it, and is
//      set back afterwards; a Play button is left alone;
//   3. the math is typeset: no raw $$, \( or \[ is left in the text;
//   4. the stylesheet of the site loads, there is no console error and no failed request
//      (the favicon aside: no page of the site declares one, so the browser asks the root);
//   5. the page does not scroll sideways at this width.
// It writes the page as screenshots one screen tall, <folder>/<page>-<width>-NN.png, to look at.
// Exit 0 when every check passes, 1 otherwise, 2 on a usage error, 3 without Playwright.
const fs = require("fs");
const http = require("http");
const path = require("path");
const os = require("os");
const { execFileSync } = require("child_process");
const { createRequire } = require("module");

function loadChromium() {
  try { return require("playwright").chromium; } catch (_) {}
  const roots = [];
  const npx = path.join(os.homedir(), ".npm", "_npx");
  if (fs.existsSync(npx)) for (const d of fs.readdirSync(npx)) roots.push(path.join(npx, d, "node_modules"));
  try { roots.push(execFileSync("npm", ["root", "-g"], { encoding: "utf8" }).trim()); } catch (_) {}
  for (const nm of roots) {
    if (!fs.existsSync(path.join(nm, "playwright", "package.json"))) continue;
    try { return createRequire(path.join(nm, "_anchor.js"))("playwright").chromium; } catch (_) {}
  }
  return null;
}

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg",
  ".webp": "image/webp", ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf", ".map": "application/json" };

function serve(root) {
  // a static server of one folder, which never answers outside it
  const server = http.createServer((req, res) => {
    const rel = decodeURIComponent(new URL(req.url, "http://x").pathname);
    let file = path.resolve(root, "." + rel);
    if (!file.startsWith(root + path.sep) && file !== root) { res.writeHead(403); return res.end(); }
    if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, "index.html");
    if (!fs.existsSync(file)) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { "Content-Type": TYPES[path.extname(file)] || "application/octet-stream" });
    fs.createReadStream(file).pipe(res);
  });
  return new Promise(ok => server.listen(0, "127.0.0.1", () => ok(server)));
}

(async () => {
  const [site, pagePath, apps, shots, width = "1280"] = process.argv.slice(2);
  if (!site || !pagePath || !apps || !shots) {
    console.error("usage: node app-check.cjs <rendered site folder> <page> <apps> <screenshot folder> [width]");
    process.exit(2);
  }
  const root = path.resolve(site);
  if (!fs.existsSync(path.join(root, pagePath))) { console.error(`no ${pagePath} in ${root}`); process.exit(2); }
  const chromium = loadChromium();
  if (!chromium) { console.error("Playwright not found; see code/tools/app_checks/README.md"); process.exit(3); }
  const server = await serve(root);
  const url = `http://127.0.0.1:${server.address().port}/${pagePath}`;
  let browser;
  try { browser = await chromium.launch({ channel: "chrome" }); } catch (_) { browser = await chromium.launch(); }
  const page = await browser.newPage({ viewport: { width: +width, height: 900 } });
  const errors = [];
  const favicon = u => /\/favicon\.ico$/.test(u || "");
  page.on("pageerror", e => errors.push("page error: " + e.message));
  page.on("console", m => { if (m.type() === "error" && !favicon(m.location().url)) errors.push("console: " + m.text()); });
  page.on("response", r => { if (r.status() >= 400 && !favicon(r.url())) errors.push(`HTTP ${r.status()} ${r.url()}`); });
  await page.goto(url, { waitUntil: "load", timeout: 60000 });
  await page.waitForTimeout(3500);
  // scroll down the page once, so every chart is laid out at this width
  await page.evaluate(async () => {
    for (let y = 0; y < document.body.scrollHeight; y += 600) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 120)); }
    window.scrollTo(0, 0);
  });
  const info = await page.evaluate(async () => {
    const wait = ms => new Promise(r => setTimeout(r, ms));
    const plots = [...document.querySelectorAll(".js-plotly-plot")];
    const controls = [];
    for (const [k, gd] of plots.entries()) {
      // what a control can change: the title, the traces shown, their data, the notes, the shapes,
      // and the type of every axis (the ratio and linear scale buttons)
      const snap = () => JSON.stringify([gd.layout.title, gd.data.map(t => [t.visible, t.x, t.y, t.z]),
        gd.layout.annotations, gd.layout.shapes,
        Object.keys(gd._fullLayout).filter(x => /^[xy]axis/.test(x)).map(x => gd._fullLayout[x].type)]);
      const bar = gd.parentNode.querySelector(".book-controls");
      if (!bar) continue;
      for (const [i, r] of [...bar.querySelectorAll("input.book-ctl-range")].entries()) {
        const before = snap(), was = r.value;
        r.value = r.value === r.max ? r.min : r.max; r.dispatchEvent(new Event("input")); await wait(150);
        controls.push([`chart ${k + 1} slider ${i + 1}`, snap() !== before]);
        r.value = was; r.dispatchEvent(new Event("input")); await wait(100);
      }
      for (const [i, s] of [...bar.querySelectorAll("select.book-ctl-select")].entries()) {
        const before = snap(), was = s.value;
        s.value = String(s.selectedIndex === s.options.length - 1 ? 0 : s.options.length - 1);
        s.dispatchEvent(new Event("change")); await wait(150);
        controls.push([`chart ${k + 1} menu ${i + 1}`, snap() !== before]);
        s.value = was; s.dispatchEvent(new Event("change")); await wait(100);
      }
      for (const [i, g] of [...bar.querySelectorAll(".book-ctl-buttons")].entries()) {
        const bs = [...g.querySelectorAll("button")];
        if (bs.some(b => b.getAttribute("aria-label") === "Play")) continue;
        const on = Math.max(0, bs.findIndex(b => b.getAttribute("aria-pressed") === "true"));
        const before = snap();
        bs[on === bs.length - 1 ? 0 : bs.length - 1].click(); await wait(150);
        controls.push([`chart ${k + 1} buttons ${i + 1}`, snap() !== before]);
        bs[on].click(); await wait(100);
      }
    }
    return {
      charts: plots.length,
      math: document.querySelectorAll("mjx-container").length,
      raw: (document.body.innerText.match(/\$\$|\\\(|\\\[/g) || []).length,
      sideways: document.documentElement.scrollWidth > window.innerWidth + 1,
      styles: [...document.styleSheets].some(s => (s.href || "").endsWith("_includes/styles.css")),
      controls,
    };
  });
  fs.mkdirSync(shots, { recursive: true });
  const height = await page.evaluate(() => document.documentElement.scrollHeight);
  const tall = +width < 600 ? 1600 : 1400;
  const stem = path.basename(pagePath, ".html") + "-" + width;
  let n = 0;
  for (let y = 0; y < height; y += tall, n++) {
    await page.screenshot({ path: path.join(shots, `${stem}-${String(n).padStart(2, "0")}.png`), fullPage: true,
                            clip: { x: 0, y, width: +width, height: Math.min(tall, height - y) } });
  }
  await browser.close();
  server.close();

  const still = info.controls.filter(([, changed]) => !changed).map(([name]) => name);
  const checks = [
    [`${info.charts} chart(s) drawn, ${apps} app(s) configured`, info.charts === +apps],
    [`${info.controls.length - still.length}/${info.controls.length} control(s) change their chart` +
      (still.length ? ` (unchanged: ${still.join(", ")})` : ""), !still.length],
    [`math typeset (${info.math} formula(s)), ${info.raw} raw delimiter(s)`, !info.raw],
    ["the stylesheet of the site loads", info.styles],
    [`${errors.length} console error(s) or failed request(s)` + (errors.length ? ": " + errors.join("; ") : ""), !errors.length],
    [`no sideways scroll at ${width} px`, !info.sideways],
  ];
  for (const [what, ok] of checks) console.log(`${ok ? "PASS" : "FAIL"}  ${what}`);
  console.log(`${n} screenshot(s) in ${shots}/${stem}-NN.png: look at every one`);
  process.exit(checks.every(([, ok]) => ok) ? 0 : 1);
})();
