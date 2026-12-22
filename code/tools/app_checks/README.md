# `code/tools/app_checks/` — the browser check of an app page

`app-check.cjs` checks one Data Apps or Model Apps page after the site has been rendered, as a reader meets it on the site.
The author runs it, and CI does not, because it needs Node and a browser, which the pinned tooling of the book does not hold.
The merge gate of the app pages is `scripts/checks/apps.py`, and this check comes after it.

```bash
quarto render build/site
node code/tools/app_checks/app-check.cjs build/site/_site apps/ch05-model-apps.html 10 <scratch>/shots
node code/tools/app_checks/app-check.cjs build/site/_site apps/ch05-model-apps.html 10 <scratch>/shots 390
.venv/bin/python code/run_all.py      # the render appends to build/site/.gitignore, and this restores it
```

The arguments are the rendered site, the page, the number of apps in its configuration, a folder for the screenshots, and a width (1280 by default).
The script serves the rendered site itself on a free local port, because a Quarto page loads its scripts as modules, which a browser refuses to load from a file.
It prints one line for each check, `PASS` or `FAIL`, and exits 1 when any check fails.

| Check | What it looks for |
|---|---|
| Charts | the page draws as many charts as its configuration has apps |
| Controls | every slider, menu and group of buttons above a chart changes that chart, then is set back |
| Math | no raw `$$`, `\(` or `\[` is left in the text |
| Stylesheet | the stylesheet of the site loads beside `apps/` |
| Errors | no console error and no failed request, apart from the favicon, which no page of the site declares |
| Width | the page does not scroll sideways at the width given |

The site moves the sliders and menus of each chart into web controls above it (`site/_includes/plotly-controls.html`), so the check moves those, as a reader would.
A Play button is left alone, because an animation changes the chart over time rather than at once.
Run it at 1280 and at 390 pixels, the width of a phone.

The script writes the page as screenshots one screen tall, and a check that passes cannot see a chart that is hard to read, so look at every one.
A chart that crowds at 390 pixels on the app page crowds on the chapter page too, because both show the same saved output.
Such a fix belongs in the chapter, and the next execution of its notebook carries it to the page.

The script finds Playwright wherever it is installed: a project install, the npx cache, or the global npm root.
It uses the system Chrome when it is there, and the Chromium of Playwright otherwise.
On a machine without either, run `npm install -g playwright` and `npx playwright install chromium` once; neither touches the repository.
The check replaces the Chrome steps of the write-data-apps and write-model-apps skills of macro102, which an agent ran by hand.
