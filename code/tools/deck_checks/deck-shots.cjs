// deck-shots.cjs — screenshot every slide of a rendered deck (fragments shown) and check it.
//
// Usage:  node deck-shots.cjs <abs path to index.html> <out dir> [width height]
//   e.g.  node code/tools/deck_checks/deck-shots.cjs "$PWD/build/companions/slides/ch01/index.html" "$SCRATCH/ch01_shots"
//
// For each slide it saves NN.png at 1280×720 (default) and reports:
//   - page errors and console errors,
//   - live plots that did not draw (no .main-svg inside .live-plot),
//   - content taller than the slide (overflow), measured on the slide's own elements.
// Exit 0 when there are no errors, undrawn plots or overflows; 1 otherwise. LOOK at every PNG anyway.
const fs = require("fs");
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

(async () => {
  const [file, out, w = "1280", h = "720"] = process.argv.slice(2);
  if (!file || !out) { console.error("usage: node deck-shots.cjs <index.html> <out dir> [w h]"); process.exit(2); }
  fs.mkdirSync(out, { recursive: true });
  const chromium = loadChromium();
  if (!chromium) { console.error("Playwright not found: npx playwright install chromium"); process.exit(3); }
  let browser;   // the system Chrome first (always current), then Playwright's own Chromium
  try { browser = await chromium.launch({ channel: "chrome" }); } catch (_) { browser = await chromium.launch(); }
  const page = await browser.newPage({ viewport: { width: +w, height: +h } });
  const errors = [];
  page.on("pageerror", e => errors.push("pageerror: " + e.message));
  page.on("console", m => { if (m.type() === "error") errors.push("console: " + m.text().slice(0, 200)); });
  await page.goto("file://" + file, { waitUntil: "load", timeout: 60000 });
  await page.waitForTimeout(2500);
  await page.evaluate(() => Reveal.slide(0, 0, 0));
  const total = await page.evaluate(() => Reveal.getTotalSlides());
  const problems = [];
  for (let k = 0; k < total; k++) {
    // show every fragment of this slide
    await page.evaluate(() => { while (Reveal.nextFragment()) {} });
    await page.waitForTimeout(900);
    const info = await page.evaluate(() => {
      const s = document.querySelector(".slides section.present:not(.stack)") ||
                document.querySelector(".slides section.present");
      const title = (s.querySelector("h1,h2") || {}).innerText || (s.id || "");
      const plots = [...s.querySelectorAll(".live-plot")];
      const undrawn = plots.filter(p => !p.querySelector(".main-svg")).map(p => p.dataset.fig);
      // overflow: the lowest bottom edge of the slide's children vs. the slide height (720)
      const scale = Reveal.getScale();
      const top = s.getBoundingClientRect().top;
      let bottom = 0;
      s.querySelectorAll(":scope > *:not(aside):not(.notes)").forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.height > 0) bottom = Math.max(bottom, (r.bottom - top) / scale);
      });
      return { title: title.slice(0, 80), plots: plots.length, undrawn, bottom: Math.round(bottom) };
    });
    const name = String(k + 1).padStart(2, "0") + ".png";
    await page.screenshot({ path: path.join(out, name) });
    const flags = [];
    if (info.undrawn.length) flags.push("UNDRAWN " + info.undrawn.join(","));
    if (info.bottom > 712) flags.push("OVERFLOW bottom=" + info.bottom);
    if (flags.length) problems.push(`${name} ${info.title}: ${flags.join("; ")}`);
    console.log(`${name}  ${info.plots ? "[plot] " : ""}${info.title}${flags.length ? "   <-- " + flags.join("; ") : ""}`);
    await page.evaluate(() => Reveal.next());
  }
  await browser.close();
  if (errors.length) console.log("\nERRORS:\n" + [...new Set(errors)].join("\n"));
  if (problems.length) console.log("\nPROBLEMS:\n" + problems.join("\n"));
  console.log(`\n${total} slides; ${errors.length} errors; ${problems.length} problem slides`);
  process.exit(errors.length || problems.length ? 1 : 0);
})();
