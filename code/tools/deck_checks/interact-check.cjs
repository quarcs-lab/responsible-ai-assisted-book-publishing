// interact-check.cjs — exercise every live Plotly figure of a rendered deck (verification Layer D).
//
// Usage:  node interact-check.cjs <abs path to index.html> [width height]
//
// For each slide with a .live-plot it:
//   1. hovers one data point (computed from the plot's own axes) and checks that Plotly reports
//      that x (catches hover offsets under reveal's CSS scaling);
//   2. applies the LAST step of every slider and every menu button through Plotly's own method
//      (restyle / relayout / update / animate) and checks the call succeeds and the figure changed
//      (title, data or layout), then restores the first step / button.
// Exit 0 when every check passes; 1 otherwise.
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
  const [file, w = "1280", h = "720"] = process.argv.slice(2);
  if (!file) { console.error("usage: node interact-check.cjs <index.html> [w h]"); process.exit(2); }
  const chromium = loadChromium();
  if (!chromium) { console.error("Playwright not found"); process.exit(3); }
  let browser;
  try { browser = await chromium.launch({ channel: "chrome" }); } catch (_) { browser = await chromium.launch(); }
  const page = await browser.newPage({ viewport: { width: +w, height: +h } });
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.goto("file://" + file, { waitUntil: "load", timeout: 60000 });
  await page.waitForTimeout(2500);
  await page.evaluate(() => Reveal.slide(0, 0, 0));
  const total = await page.evaluate(() => Reveal.getTotalSlides());
  let failed = 0, plots = 0;
  for (let k = 0; k < total; k++) {
    await page.evaluate(() => { while (Reveal.nextFragment()) {} });   // next() must leave the slide
    const has = await page.evaluate(() => !!Reveal.getCurrentSlide().querySelector(".live-plot"));
    if (has) {
      // wait until the lazy loader has drawn this slide's plot
      await page.waitForFunction(() => {
        const gd = Reveal.getCurrentSlide().querySelector(".live-plot");
        return gd && gd.layout && gd.querySelector(".main-svg");
      }, null, { timeout: 8000 }).catch(() => {});
      await page.waitForTimeout(400);
      plots++;
      // 1. hover
      const target = await page.evaluate(() => {
        const gd = Reveal.getCurrentSlide().querySelector(".live-plot");
        const drag = gd.querySelector(".nsewdrag");
        if (!drag || !gd.calcdata) return null;
        const r = drag.getBoundingClientRect(), xa = gd._fullLayout.xaxis, ya = gd._fullLayout.yaxis;
        const s = r.width / xa._length;
        const cd = gd.calcdata.find(c => c[0] && c[0].trace.visible === true && c.length > 5 &&
                                        c[0].trace.hoverinfo !== "skip" && c.some(q => typeof q.x === "number"));
        if (!cd) return null;
        // a bar's end is outside the bar, so aim at its middle (horizontal bars: along x)
        // (histograms too: their calcdata are bins with a base, Appendix G plot2)
        const bar = ["bar", "histogram"].includes(cd[0].trace.type), hbar = bar && cd[0].trace.orientation === "h";
        // aim only at points inside the visible x range (Ch20 Fig. 8 opens zoomed on 1991–2004)
        const lo = Math.min(xa.r2c(xa.range[0]), xa.r2c(xa.range[1]));
        const hi = Math.max(xa.r2c(xa.range[0]), xa.r2c(xa.range[1]));
        // and only at real points: a series may start with gaps (Appendix C plot5)
        const ok = cd.filter(q => isFinite(q.x) && isFinite(q.y));
        const vis = ok.filter(q => q.x >= lo && q.x <= hi), pool = vis.length > 5 ? vis : (ok.length ? ok : cd);
        let p = pool[Math.floor(pool.length * 0.6)];
        // a near-zero bar is a pixel tall and cannot be hovered: aim at the longest bar instead
        if (bar) p = pool.reduce((m, q) => Math.abs((hbar ? q.x : q.y) - (q.b || 0)) >
                                        Math.abs((hbar ? m.x : m.y) - (m.b || 0)) ? q : m, p);
        if (!isFinite(p.x) || !isFinite(p.y)) return null;
        const px = hbar ? ((p.b || 0) + p.x) / 2 : p.x;
        const py = bar && !hbar ? ((p.b || 0) + p.y) / 2 : p.y;
        // markers-only scatters (e.g. 84 countries): overlapping markers may report a neighbour a few px away
        const tol = (cd[0].trace.type === "scatter" && cd[0].trace.mode === "markers") ? 4 : 2;
        return { id: gd.dataset.fig, want: p.x, tol, x: r.left + xa.c2p(px) * s, y: r.top + ya.c2p(py) * s };
      });
      let hover = "n/a";
      if (target) {
        await page.mouse.move(target.x, target.y);
        await page.waitForTimeout(500);
        const got = await page.evaluate(() => {
          const gd = Reveal.getCurrentSlide().querySelector(".live-plot");
          return gd._hoverdata ? gd._hoverdata.map(d => d.x) : null;
        });
        // compare in axis pixels (date axes report "2000-01-01" for 946684800000); within 2 px,
        // because in a dense series (e.g. 1,280 months) the next point is less than a pixel away,
        // while a scaling offset moves the hover by tens of pixels
        const ok = got && await page.evaluate(([g, want, tol]) => {
          const xa = Reveal.getCurrentSlide().querySelector(".live-plot")._fullLayout.xaxis;
          return g.some(x => Math.abs(xa.c2p(xa.d2c(x)) - xa.c2p(want)) <= tol ||
            // grouped bars on a category axis: hover reports the category, the bar sits off its centre
            (xa.type === "category" && xa.d2c(x) === Math.round(want)));
        }, [got, target.want, target.tol]);
        hover = ok ? "ok" : "FAIL (wanted " + target.want + ", got " + JSON.stringify(got) + ")";
        await page.mouse.move(5, 5);
      }
      // 2. sliders and menus
      const res = await page.evaluate(async () => {
        const gd = Reveal.getCurrentSlide().querySelector(".live-plot");
        if (!gd.layout) return ["NOT DRAWN"];
        // also watch every attribute a control sets (e.g. a restyle of `stackgroup`), so a pure
        // style change is not reported as NO CHANGE
        const watched = new Set();
        const watch = args => (args || []).forEach(a => {
          if (a && typeof a === "object" && !Array.isArray(a)) Object.keys(a).forEach(k => watched.add(k));
        });
        for (const s of gd.layout.sliders || []) (s.steps || []).forEach(st => watch(st.args));
        for (const m of gd.layout.updatemenus || []) (m.buttons || []).forEach(b => watch(b.args));
        const get = (o, k) => k.split(".").reduce((v, p) => (v == null ? v : v[p]), o);
        const snap = () => JSON.stringify([gd._fullLayout.title && gd._fullLayout.title.text,
          gd.data.map(t => t.visible), (gd.layout.annotations || []).map(a => a.text), gd.layout.yaxis && gd.layout.yaxis.type,
          [...watched].map(k => [get(gd.layout, k), gd.data.map(t => get(t, k))]),
          // animation frames change the data itself, so add a digest of every trace's x and y
          // (and z: the frames of a map, Ch19, change only its z values)
          gd.data.map(t => ["x", "y", "z"].map(a => Array.isArray(t[a]) ? t[a].reduce((s, v) => s + (+v || 0), 0) : null))]);
        const out = [];
        const run = async (m, args) => { await Plotly[m](gd, ...(args || [])); };
        for (const [i, s] of (gd.layout.sliders || []).entries()) {
          const steps = s.steps || [];
          if (steps.length < 2) continue;
          const before = snap();
          const act = s.active || 0, other = act === steps.length - 1 ? 0 : steps.length - 1;
          try { await run(steps[other].method, steps[other].args);
                out.push(`slider${i}: ${snap() !== before ? "ok" : "NO CHANGE"}`);
                await run(steps[act].method, steps[act].args);
          } catch (e) { out.push(`slider${i}: ERROR ${e.message}`); }
        }
        for (const [i, m] of (gd.layout.updatemenus || []).entries()) {
          const bs = m.buttons || [];
          for (const [j, b] of bs.entries()) {
            if (j === (m.active || 0)) continue;
            // a pause button (animate to [null]) only stops a running animation: nothing to check
            if (b.method === "animate" && Array.isArray(b.args && b.args[0]) && b.args[0][0] === null) {
              out.push(`menu${i}.${j} "${b.label}": pause (skipped)`); continue; }
            const before = snap();
            try { await run(b.method, b.args);
                  out.push(`menu${i}.${j} "${b.label}": ${snap() !== before ? "ok" : "NO CHANGE"}`);
                  const a = bs[m.active || 0]; await run(a.method, a.args);
            } catch (e) { out.push(`menu${i}.${j}: ERROR ${e.message}`); }
          }
        }
        return out;
      });
      const bad = (hover !== "ok" && hover !== "n/a") || res.some(r => /NO CHANGE|ERROR|NOT DRAWN/.test(r));
      if (bad) failed++;
      const id = target ? target.id : await page.evaluate(() => Reveal.getCurrentSlide().querySelector(".live-plot").dataset.fig);
      console.log(`${bad ? "[✗]" : "[✓]"} slide ${k + 1} ${id}: hover ${hover}; ${res.length ? res.join(", ") : "no slider/menu"}`);
    }
    await page.evaluate(() => Reveal.next());
    await page.waitForTimeout(150);
  }
  await browser.close();
  if (errors.length) { console.log("page errors:\n" + errors.join("\n")); failed++; }
  console.log(`\n${plots} live plots checked, ${failed} with problems`);
  process.exit(failed ? 1 : 0);
})();
