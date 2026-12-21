# `scripts/cloud/`: a Claude Code cloud session for this repository

A cloud session is lane 2 of the remote workflow (issue #8), and it runs on a fresh Ubuntu machine at Anthropic rather than on your computer.
You start it from the Code tab of the Claude app or from claude.ai/code, so a phone is enough.
This folder holds the one script that the cloud environment needs, and this page lists the settings you enter once.

## One-time setup, by the owner

1. Open claude.ai/code, choose this repository, and create an environment for it.
2. Leave the network level at Limited with Allow package managers checked, which is the default, and add no extra domains.
   PyPI and the GitHub release downloads that `uv` uses for Python are already on the default list.
3. Paste the whole of `scripts/cloud/setup.sh` into the Setup script field.
   It installs the Python version that `.python-version` pins, and the cloud keeps a snapshot of the machine for about two days, so later sessions start with it in place.
4. Leave the environment variables empty.
   Anyone who uses the environment can read them, so a token never goes there.

## What happens in each session

The setup script prepares the machine, and the SessionStart hook in `.claude/hooks/session-start.sh` prepares the project.
The hook builds `.venv/` from the hash-locked `requirements.txt` on the pinned Python and writes the test fixtures, exactly as it does on your computer.
If the Python it finds differs from `.python-version`, it prints a warning, because committed outputs made on a different interpreter may not match.

## How to check it

Start a session and ask Claude to run `.venv/bin/python --version` and `.venv/bin/python -m pytest -q`.
The version should match `.python-version`, and the tests should pass.
The same sequence runs on a fresh Ubuntu runner in `.github/workflows/cloud-setup.yml` whenever one of these files changes, so a broken setup shows up in a pull request before it reaches a session.

## Limits worth knowing

Once Claude has pushed a branch, the session offers a button that opens the pull request, which is the route to use if `gh` cannot reach GitHub from the session.
This repository commits its small raw file, so a session downloads no data.
In a project whose large files live in the data store (D-0027), the SessionStart hook names any that are missing, and `.venv/bin/python code/tools/datastore.py pull` fetches and checks them.
Whether that download works from a cloud session on a private repository has not been tested yet; if it fails, the fallback is a public companion repository for the data, read with `pull --via https`.
Since issue #11, Linux produces the committed outputs with the math pinned (D-0025), so a cloud session should rebuild them byte for byte.
