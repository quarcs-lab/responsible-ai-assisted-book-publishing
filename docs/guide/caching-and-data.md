# Caching and data: why a rerun skips work, and where large files live

This guide is for anyone who runs the pipeline or adds data to a project: the owner, a student, a research assistant.
It covers three things that save time without weakening the evidence: the stage cache, the reference system, and the data store for large files.
Each one has a rule that keeps it honest, and the rule matters more than the time it saves.

## The stage cache

`code/run_all.py` runs the five stages in order, but it skips a stage whose inputs, code and environment have not changed since its last successful run.
A skipped stage must also find its outputs exactly as it left them, so an edited table, a deleted figure or a `git checkout` makes it run again.
The pipeline prints one line per stage saying whether it ran and why, and a last line that counts both.

```bash
.venv/bin/python code/run_all.py            # run what changed, skip the rest
.venv/bin/python code/run_all.py --force    # run every stage, whatever the cache says
```

Run with `--force` whenever you doubt the cache, and before you report a result as reproduced.
The `reproduce` check in CI always uses `--force`, so the proof that the outputs reproduce never comes from a skipped stage.
`code/README.md` lists what goes into the key of each stage, and `DECISIONS.md` entry D-0026 says why the cache is built this way.

The cache never shares results between machines, because its key includes the machine and every installed package on purpose.
A result built on a Mac is not reused on Linux, and a result built in one cloud session is not reused in the next.
To reuse a heavy result across machines, treat it as an input and keep it in the data store, as described below.

## The reference system is Linux

The committed tables, figures and replication files are the ones that Linux produces in the `reproduce` job of CI.
A Mac uses a different math library, which moves the last digits of a few values in `data/clean/panel.parquet` and nothing that the paper prints.
So after a run on a Mac, `git status` shows that file as changed, and it must not be committed.

Restore it with `git restore data/clean/panel.parquet`, and the next run on the Mac then reruns stage 05 once, because the restored file is not what the Mac wrote.
To check a Mac rebuild properly, run `.venv/bin/python scripts/checks/compare_outputs.py`, which rebuilds in a scratch folder and compares every output within a tolerance.
When an output must change on purpose, commit the copy that the `reproduce` job keeps as its artifact, never the copy from the Mac.

## The data store for large files

A file too large for git, such as a raster, a large panel or a heavy intermediate result, lives in the data store.
The store is a GitHub Release of the repository, and each file is kept as assets named after the SHA-256 of their bytes.
The committed file `data/STORE.lock` records the digest of every file and part, so a pull request shows exactly which bytes a commit depends on.

To get the files a project needs, on any machine, run the tool from the project folder:

```bash
.venv/bin/python code/tools/datastore.py status           # what the lock lists, and what is here; no network
.venv/bin/python code/tools/datastore.py pull             # fetch what is missing, every digest checked
.venv/bin/python code/tools/datastore.py verify --remote  # rehash what is here, and check the release
```

`pull` downloads into a scratch folder, checks every part and the whole file, and only then puts the file in place.
It never overwrites a file you already have, it creates only files that git ignores, and it follows no symbolic link.
A session in the cloud or on the work Mac reports a missing file when it starts, with this same command.

## Adding a large file to the store

Adding a file is a change to the project, so it goes through an issue and a pull request like any other.
Only the owner or a person with write access can upload, and an agent must ask before it does.
The steps below keep the file itself out of git and put its digest under review.

1. Put the file in place, for example under `data/raw/`, and add its path to `.gitignore`.
2. Document its source, version and checksum in `data/raw/README.md`, as for any raw input.
3. Run `.venv/bin/python code/tools/datastore.py push data/raw/<file>` and read the plan it prints.
4. Run the same command with `--yes` to upload; it reads back the digest GitHub computed and records the file only if it matches.
5. Commit `.gitignore`, the README and `data/STORE.lock` on your branch, and open a pull request.

A file of 2000 MiB or more is split into parts, because GitHub accepts no asset of 2 GiB or more.
One release holds at most 1000 assets, so a full store continues in a new release whose name you set in the lock.
Deleting a release or an asset is refused to agents, because an older commit may still need the bytes it holds.

## When the repository is private

`pull` uses `gh`, which signs in as you, so it works for a private repository on any computer where `gh` is signed in.
The `reproduce` job of CI runs `pull` before it rebuilds, signed in with the token of its own run, so a pipeline input kept in the store reaches the runner with every digest checked.
Whether it also works from a Claude cloud session on a private repository is being tested on the branch `claude/datastore-cloud-test`.
If it does not, the fallback is a public companion repository for the data, named in the field `repo` of the lock and read with `pull --via https`, which needs no sign-in.

## Where the commands on this page were run

`code/run_all.py` was run twice on the work Mac on 18 December 2026: the first run reran stage 05 and found four stages up to date, and the second found all five up to date.
`git restore data/clean/panel.parquet` was run right after, and it left the working tree clean.
`code/run_all.py --force` was run the same day on the branch of issue #12, where `LOG.md` records its timings.
The data store commands `status`, `pull`, `verify --remote` and `push`, with and without `--yes`, were run the same day on the branch `claude/datastore-cloud-test`, against a test release named `datastore-test`, while `compare_outputs.py` was last run for issue #11.
