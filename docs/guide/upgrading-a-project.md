# Upgrading a project to a newer version of the template

This guide is for the owner, at a desk, bringing a project made from an earlier template up to a new version of its shared core.
It uses `scripts/template/upgrade.py`, which runs from the template folder and writes into the project folder only when asked.
The upgrade arrives in the project as an ordinary pull request, so it is reviewed like any other high-risk change.

## What the upgrade changes, and what it never touches

The file `.template/manifest.toml` sorts every file of the template into kinds.
Core files belong to the template: the gates, the hooks, the workflows, the lanes, the data store, the guides and their tests.
The project owns everything that knows its data, its model or its paper, and the tool never writes those files.

Two files are shared by halves.
In `CLAUDE.md` the template owns everything from section 2 to the end, and in `docs/style_guide_carlos.md` everything from the section Scope to the end.
Each shared half sits between two lines that carry `TEMPLATE-CORE:BEGIN` and `TEMPLATE-CORE:END`, and the project keeps what is above, such as its section 1 and its local variances.

The tool replaces a core file only when the copy in the project equals some version that the template itself once had.
A file that the project has changed is a conflict, and the tool leaves it exactly as it is and lists it.
It never decides between your change and the template's, because that decision needs a person who knows why the project changed it.

## Step 1: bring the template folder up to date

Run everything from the folder of the template, with its own environment:

```bash
cd ~/Documents/GitHub/responsible-ai-assisted-research-102
git switch main
git pull --ff-only
git fetch --tags
```

The tool reads the template at a tag, by default the newest one named like `v3.0.0`, and never from files you have not committed.
Name another version with `--ref`, for example `--ref v3.0.0` or `--ref main`.
Reading from a tag means that the same command gives the same upgrade on any machine, months later.

## Step 2: see the plan, which changes nothing

```bash
.venv/bin/python scripts/template/upgrade.py check --project ../project2026x
```

The report lists, by kind, the files the upgrade would add, update or remove, the conflicts, and the core block of each shared file.
It also lists project files where the template keeps another version worth reading, such as `.gitignore` or `code/run_all.py`, which you compare by hand if you wish.
The command exits with 0 when the project is current and with 1 when there is anything to do, and it writes nothing.

## Step 3: decide each conflict

Read the difference for each conflicted file:

```bash
.venv/bin/python scripts/template/upgrade.py diff --project ../project2026x .github/workflows/build-manuscript.yml
```

There are three answers, and each one is a sentence in the pull request later.
Keep the project version when its change is still needed, and take the template version, with `--take-template PATH` in step 4, when the change is no longer needed.
Merge the two by hand after the upgrade when both matter, and expect the file to show as a conflict again at the next upgrade, where `diff` makes the review quick.

A project can also keep a shared file for good, for example a workflow that does not fit its layout.
List it in `.template/local.toml` in the project, commit that file, and the tool then never adds, updates or removes it:

```toml
own = [".github/workflows/reproduce.yml"]
```

## Step 4: apply it on a branch of the project

The tool writes only into a clean project, on a branch other than `main`, and it commits nothing:

```bash
cd ../project2026x
git switch main
git pull --ff-only
git switch -c template-upgrade-v3.0.0
cd ../responsible-ai-assisted-research-102
.venv/bin/python scripts/template/upgrade.py apply --project ../project2026x --report /tmp/upgrade-project2026x.md
```

Add `--take-template PATH` once for each conflict you decided to resolve in favor of the template.
The file `.template/installed.json` in the project then records the version and the commit of the template that was installed.
The report is written in Markdown, so it can serve as the description of the pull request.

## Step 5: run the project, then open the pull request

In the project folder, run the pipeline and the merge gate before you commit anything:

```bash
.venv/bin/python code/run_all.py
.venv/bin/python -m pytest
.venv/bin/python scripts/checks/run_all.py
```

A new core test that fails here usually means the project lacks something the new core expects, which the report helps you find.
Commit the upgrade as one commit, push the branch, and open a pull request with the report as its description.
It is a high-risk pull request, so it waits for your reading at a desk and the label `desk-reviewed`.

After the merge, apply the GitHub settings that the new version expects, following step 4 of `starting-a-project.md`.
A new version may add a label, a variable or a required check, and the settings script reports each one with `check`.
Run `upgrade.py check` once more afterwards, and it should report nothing to do apart from the conflicts you chose to keep.

## What the first upgrade of the nine projects looks like

The nine projects were made from earlier versions, and none of them carries the markers or the manifest yet.
On 18 December 2026, before the version 3.0.0 tag existed, `check` ran on each of them against the branch of issue #15, and the table gives what it found.
Every conflict in the pilot project turned out to be a change that the project itself had made, which is why the tool reports them rather than replacing them.

| Project | Added | Updated | Core block adopted | Conflicts | Compare by hand |
|---|---|---|---|---|---|
| project2026x | 53 | 1 | 0 | 15 | 8 |
| project2021q2 | 53 | 0 | 0 | 19 | 8 |
| project2024n3 | 53 | 2 | 1 | 11 | 6 |
| project2026a | 78 | 0 | 0 | 4 | 10 |
| project2026d | 53 | 4 | 1 | 6 | 6 |
| project2026f | 78 | 0 | 0 | 4 | 10 |
| project2026i | 82 | 0 | 0 | 1 | 10 |
| project2026k | 62 | 1 | 1 | 5 | 7 |
| project2026v | 72 | 0 | 0 | 10 | 10 |

Most of the added files are the new machinery of version 3: the guard, the risk gate, the lanes, the data store and the guides.
Projects 2026a, 2026f and 2026i receive more, because they lack most of the current core, and 2026i also has a layout of its own.
For those projects, list in `.template/local.toml` any workflow that does not fit before you apply, rather than deleting it after.

## Where the commands on this page were run

The `check` runs in the table ran on the work Mac on 18 December 2026, from the template at the commit of issue #15 named with `--ref HEAD`, and `git status` in each project was the same before and after.
The template checked against its own commit reported all 84 shared files as current, this guide among them.
Version 3.0.1 (issue #42) made the shared files generic, and the same `check` of project2026x then reported 13 conflicts rather than 15.
Nine of the 13 hold only the edits that named the project's own scripts and data, which the generic version of each file makes unnecessary, so for them `--take-template` is the expected choice.
The other four, the agent settings, the manuscript workflow, the `/submission` command and `CLAUDE.md`, hold real choices of the project.
The template checked against the commit of issue #42 reported all 84 of its shared files as current.
`apply` has not yet run on a real project, only on the test fixtures of `scripts/tests/test_template_upgrade.py`, and the upgrade of the nine projects waits until a new project, project2026c, has tested version 3 from its first commit (#17).
