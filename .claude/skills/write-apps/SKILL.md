---
name: write-apps
description: "Write and check the two code-free app pages of one chapter of the book. The Data Apps page gathers the live data charts of the chapter (the website versions, with their menus, buttons and sliders) under its section headings, each with a title, a one-line hint and its Sources note. The Model Apps page gathers its live model charts, and the data charts whose slider moves a model parameter, each with a title, a hint, the key equations, a takeaway that holds at every slider step, and its Source note. It writes companions/apps/data_apps/chNN.json and model_apps/chNN.json, builds and renders the pages with stage 05, passes the apps gate (every number traced to the notebook or to its chart), checks each page in a browser at desktop and phone width, links both from the chapter with the data_apps_url and model_apps_url tokens, and opens a pull request. Use when the user asks to write, rebuild or check the apps, data apps or model apps of a chapter, for example /write-apps 5, optionally with --force."
argument-hint: "<N> [--force] [--no-verify]"
---

# write-apps

This skill writes the two app pages of one chapter, for readers who want to explore the data and the models without any code.
Each app is a live chart of the executed notebook, so a page shows nothing the chapter did not draw, and its controls work as they do in the chapter.
The skill writes only the words around each chart, while stage 05 builds and renders the pages from them.

The rules for every part of a page live in two references.
[data-apps-conventions.md](references/data-apps-conventions.md) gives the frame, the titles and the hints, and [model-apps-conventions.md](references/model-apps-conventions.md) adds the hybrids, the equations and the takeaways.
Read both before the first entry.

## Fixed facts

- A page is one configuration, `companions/apps/data_apps/chNN.json` or `companions/apps/model_apps/chNN.json`, and nothing else is committed for it.
  A data entry is `{match, title, hint}`, and a model entry adds `equations`, an optional `where` and `takeaway`; `match` is a piece of the code of the chart cell.
- Stage 05 (`code/05_companions.py`) builds each page from its configuration and the saved charts of `notebooks/<slug>.ipynb`.
  It renders the page with Quarto on its own, in the format of the site, into `build/companions/apps/chNN-data-apps.html` and `chNN-model-apps.html`.
- Stage 06 puts `apps/` on the site, and the hub, `llms.txt` and `ai/book.json` name each page.
- The apps gate (`scripts/checks/apps.py`) blocks a merge on anything that would stop stage 05 (A1) and on a number that neither the notebook nor its chart holds (A2).
  It also blocks a chapter that links a page it lacks (A3).
- `code/apps.py` is the module behind all of this: the walk of the notebook, the checks of a configuration, the page and its render.
  `.venv/bin/python code/apps.py list data N` and `list model N` print what an author needs to write a configuration.
- The browser check is `code/tools/app_checks/app-check.cjs`, which needs Node and Playwright, which never enter `.venv`.

## What this skill does not do

- It never executes a notebook: the apps are the saved charts.
  If a chart must change, change the chapter first, then rebuild.
- It writes no page by hand: a page that looks wrong is fixed in its configuration or in `code/apps.py`.
- It changes nothing in the chapter except the badges.
- It never merges, never publishes the site and never pushes to a sibling repository unless the user asked for it in the conversation.

## Workflow

### 0. Pre-flight

1. Read the issue and work on its branch, `issue-<N>-<slug>` (CLAUDE.md, section 7).
2. Parse `N`, a chapter of `book.yml`, and the flags `--force` and `--no-verify`; refuse any other flag.
3. Stop and say so when the chapter has no executed notebook `notebooks/<slug>.ipynb`.
4. If a configuration of the chapter exists and `--force` was not given, keep it, and only fix what stage 05 or the gate reports.

### 1. List the apps

```bash
.venv/bin/python code/apps.py list data N
.venv/bin/python code/apps.py list model N
```

- The data listing gives each app with its section, its figure heading, a suggested `match` line and its controls.
- The model listing gives the model apps the same way, then the hybrid candidates and the tagged equations of the Model overview.
- A kind with no app gets no configuration and no badge; report it as "no data apps" or "no model apps".

### 2. Write the configurations

1. Read the chapter around each figure: its Goal, its What to notice, its Model overview and its note.
2. Write one entry for each listed app, in chapter order, and judge each hybrid candidate by the rule of the model conventions.
3. Shorten each `match` to a unique, stable start, such as `# @title Website version: Fig. 2 `.
4. Write each title, hint, equation, `where` line and takeaway as the conventions say, in the house style.
5. Make every takeaway true at every step of its slider, as the model listing prints them, including the steps that reverse the experiment or change nothing.

### 3. Build

```bash
.venv/bin/python code/run_all.py
```

Stage 05 checks every configuration before it renders any page, and stops on a problem with its file.
When it stops, it writes nothing, so the last good build stays in place.
A failed render stops it the same way, with the message of Quarto after the name of the configuration.

### 4. Pass the gate and read the numbers

```bash
.venv/bin/python scripts/checks/apps.py
.venv/bin/python scripts/checks/apps.py --numbers chNN
```

The gate must report no problem.
The listing shows every number of both pages with the places that hold it, its own chart first, and a number the notebook prints for another reason passes the gate.
So read each number beside the place it names, and check by hand every number inside an equation or a `where` line, which the gate does not read.

### 5. Check the pages in a browser (skip with `--no-verify`)

```bash
quarto render build/site
node code/tools/app_checks/app-check.cjs build/site/_site apps/chNN-model-apps.html <apps> <scratch>/shots
node code/tools/app_checks/app-check.cjs build/site/_site apps/chNN-model-apps.html <apps> <scratch>/shots 390
.venv/bin/python code/run_all.py
```

- Run the check on each page at 1280 and at 390 pixels, with the number of apps of its configuration.
  Every line must read `PASS`: the charts, the controls, the math, the stylesheet, no error and no sideways scroll.
- Look at every screenshot, because a check that passes cannot see a chart that is hard to read.
  A chart that crowds at 390 pixels crowds on the chapter page too, so report it as a problem of the chapter.
- The last `run_all` restores `build/site/.gitignore`, which the render appends to.

### 6. Link, check and open the pull request

1. Add the badges after the Lecture Slides badge (or the last badge) on the first line of `src/<slug>.qmd`, Data Apps first:
   `[![Open Data Apps](https://img.shields.io/badge/Open-Data_Apps-16a085?logo=plotly&logoColor=white)]({{< book data_apps_url >}})`
   `[![Open Model Apps](https://img.shields.io/badge/Open-Model_Apps-e67e22?logo=plotly&logoColor=white)]({{< book model_apps_url >}})`
2. Run `.venv/bin/python code/run_all.py`; stage 03 takes the prose-only path and keeps the outputs.
3. Run the merge gate: `.venv/bin/python -m pytest` and `.venv/bin/python scripts/checks/run_all.py`.
4. Commit in reviewable steps, each with `Refs #<issue>`: the configurations, then the badges with the rebuilt notebook.
5. Append a dated bullet to `LOG.md`.
6. Push the branch and open the pull request with `Closes #<issue>`, with the report below in its body.

### 7. The report

```text
Apps written: Chapter N, <chapter title>
   Data Apps: <d> apps   |  Model Apps: <m> apps (<h> hybrids)
   Gate: 0 problems   |  numbers: <n>, read in context: <n>, in math checked by hand: <k>
   Browser: <pages> pages at 1280 and 390 px, <c> controls change their chart, <s> screenshots, all looked at
   Pull request: <url>   (the pages go live when a human merges it and the book is published)
```

## Reference files

- [references/data-apps-conventions.md](references/data-apps-conventions.md): the frame, what counts as a data app, titles, hints, numbers and the badge.
- [references/model-apps-conventions.md](references/model-apps-conventions.md): model apps and hybrids, titles, hints, equations, takeaways and the badge.
- `code/apps.py`, `code/tools/app_checks/` and `scripts/checks/apps.py`.

## Acceptance tests

- The four sample configurations pass the apps gate with no problem.
- Chapter 1 has 8 data apps and 2 model apps, and Chapter 5 has 4 data apps and 10 model apps, one of them a hybrid.
- On each of the four pages, the browser check passes at 1280 and 390 pixels, and every control changes its chart: 9, 2, 4 and 13 controls.
- A run changes no file outside the two configurations, the chapter source, its notebook, and `LOG.md`.

## Version

- 1.0 of this template, ported on 2026-12-22 from the write-data-apps and write-model-apps skills of macro102 (commit 38fffa2).
- The two skills became one, because one chapter has both pages and one gate checks both.
- The badge helper, the page check and the publish script of macro102 were left out.
  The badges are tokens, stage 05 builds every page on every run, and the apps gate checks them.
- The Chrome steps became `code/tools/app_checks/app-check.cjs`, and the Bolivia rules of macro102 stay with its charts.
