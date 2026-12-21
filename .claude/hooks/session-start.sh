#!/usr/bin/env bash
# SessionStart hook: make sure the pinned Python environment exists, so the
# workflow runs from any device without a setup step typed into a terminal.
#
# What it does, and nothing more:
#   1. If .venv/ already exists and was built by this hook from the current
#      requirements.txt, it exits at once. This is the common case.
#   2. If .venv/ exists but was built by hand (no stamp file), it is left alone.
#      A local environment you made yourself is never rebuilt behind your back.
#   3. Otherwise it creates .venv/ and installs the HASH-LOCKED requirements.txt,
#      preferring uv and the interpreter named in .python-version, then falls
#      back to the system python3. The install is --require-hashes against the
#      generated lock, so a package swapped on the index is refused.
#   4. It writes the synthetic test fixtures if they are missing, exactly as CI
#      does, so pytest never skips the fixture suites.
#   5. If data/STORE.lock lists a large file that is not here, it says so in
#      one line, with the command that fetches it (issue #13). It downloads
#      nothing itself.
#
# It writes only into .venv/ and scripts/tests/fixtures/generated/, both of
# which are git-ignored, plus core.hooksPath in the local git config of this clone. It never touches data/, tables/, figures/ or any
# committed file, and it never makes the session fail: a problem is reported
# in one line and the session carries on.

cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../..}" || exit 0

# Point git at the versioned hooks in .githooks/ (issue #5), so the pre-commit
# hygiene check runs for every commit in this clone. A hooks path someone set on
# purpose is left alone, and the guard refuses an agent that tries to change it.
if [ -z "$(git config --local --get core.hooksPath 2>/dev/null)" ]; then
  git config --local core.hooksPath .githooks 2>/dev/null || true
fi

VENV=.venv
PY="$VENV/bin/python"
STAMP="$VENV/.requirements.sha256"
LOG="$VENV/setup.log"
want=$(sha256sum requirements.txt 2>/dev/null | cut -d' ' -f1)

fixtures() {
  # Every fixture generator writes planted_truth.json (scripts/tests/conftest.py
  # reads it), so its absence is the one test that fits any project (issue #46).
  # A repository without a fixture generator has no fixture suite to skip.
  if [ -f scripts/tests/fixtures/make_fixtures.py ] \
     && [ ! -f scripts/tests/fixtures/generated/planted_truth.json ]; then
    "$PY" scripts/tests/fixtures/make_fixtures.py >>"$LOG" 2>&1 \
      || echo "[setup] Could not write the test fixtures; see $LOG."
  fi
  # Large files listed in data/STORE.lock (issue #13): one line if any is
  # missing, with the command that fetches it. Nothing is downloaded here, so
  # a session starts fast and offline: the status hashes nothing, writes
  # nothing and reaches no network.
  if [ -f data/STORE.lock ] && [ -f code/tools/datastore.py ]; then
    note=$("$PY" code/tools/datastore.py status --quiet 2>/dev/null)
    [ -n "$note" ] && echo "[setup] $note"
  fi
  return 0
}

if [ -x "$PY" ]; then
  if [ ! -f "$STAMP" ]; then
    # Hand-built environment: respect it.
    fixtures
    exit 0
  fi
  if [ "$(cat "$STAMP")" = "$want" ]; then
    fixtures
    exit 0
  fi
  echo "[setup] requirements.txt changed; updating .venv to the new pins."
else
  echo "[setup] No .venv found; creating it from requirements.txt."
  if command -v uv >/dev/null 2>&1; then
    # The interpreter named in .python-version, which uv installs when it is
    # missing (issue #8). The fallbacks below take whatever python3 exists,
    # and the version check after them says so out loud.
    uv python install -q >/dev/null 2>&1
    uv venv -q "$VENV" >/dev/null 2>&1 \
      || uv venv -q --python python3 "$VENV" >/dev/null 2>&1
  fi
  [ -x "$PY" ] || python3 -m venv "$VENV" >/dev/null 2>&1
  pinned=$(tr -d '[:space:]' < .python-version 2>/dev/null)
  actual=$("$PY" -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])' 2>/dev/null)
  case "$actual" in
    "$pinned" | "$pinned".*) ;;
    *) echo "[setup] Warning: .venv runs Python ${actual:-unknown}, not the pinned ${pinned:-?} from .python-version; outputs may differ from the committed ones." ;;
  esac
fi

if [ ! -x "$PY" ]; then
  echo "[setup] Could not create .venv (no uv and no usable python3). Ask Claude to run: uv venv && uv pip install --require-hashes -r requirements.txt"
  exit 0
fi

: >"$LOG"
if command -v uv >/dev/null 2>&1; then
  uv pip install -q --python "$PY" --require-hashes -r requirements.txt >>"$LOG" 2>&1
else
  "$PY" -m pip install -q --require-hashes -r requirements.txt >>"$LOG" 2>&1
fi
if [ $? -ne 0 ]; then
  echo "[setup] Installing requirements.txt failed; see $LOG."
  exit 0
fi

echo "$want" >"$STAMP"
fixtures
echo "[setup] .venv ready: $("$PY" --version 2>&1), pinned requirements installed."
exit 0
