#!/bin/bash
# Setup script for a Claude Code cloud environment (lane 2, issue #8).
#
# Paste this whole file into the environment's "Setup script" field
# (claude.ai/code, environment settings). It runs as root on a fresh Ubuntu VM
# before Claude Code starts, and the VM is snapshotted after it, so what it
# installs is reused by every new session for about two days.
#
# It provisions the VM only, as the cloud documentation advises: it installs the
# Python version this project pins, which the default image does not carry. It
# does not read the repository, because the documentation does not promise that
# the clone exists yet when this runs. The project's own setup (the .venv/ built
# from the hash-locked requirements, the test fixtures) is done by the
# SessionStart hook, .claude/hooks/session-start.sh, which runs in every session,
# local or cloud, with the repository root known.
#
# Safe to run twice: the second run finds the Python and changes nothing.
# It never fails the session: a problem is reported in one line.

# Keep equal to .python-version (scripts/tests/test_cloud_setup.py checks it).
PYTHON_VERSION=3.14

if ! command -v uv >/dev/null 2>&1; then
  echo "[cloud-setup] uv is not on this image; the SessionStart hook will fall back to the system python3."
  exit 0
fi

if uv python find --system "$PYTHON_VERSION" >/dev/null 2>&1; then
  echo "[cloud-setup] Python $PYTHON_VERSION already present: $(uv python find --system "$PYTHON_VERSION")"
  exit 0
fi

if uv python install "$PYTHON_VERSION"; then
  echo "[cloud-setup] Installed Python $PYTHON_VERSION: $(uv python find --system "$PYTHON_VERSION")"
else
  echo "[cloud-setup] Could not install Python $PYTHON_VERSION (network level? it needs github.com release assets)."
fi
exit 0
