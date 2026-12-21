"""Run every prose check on the book sources that ship.

    python scripts/checks/run_all.py              report; exit 1 on hard violations
    python scripts/checks/run_all.py --publish    additionally fail on any [PENDING]
                                                  or [FILL] marker left in a source

The default run is the one CI runs on every push: the style rules and the
bibliography, over every chapter source under src/. `--publish` adds the gate
that only matters when the book is about to leave the building: no placeholder
survives in a page a reader would see.

AN UNCONFIGURED GATE MUST NEVER LOOK LIKE A SATISFIED ONE. When there is no
chapter source yet, the style gate prints SKIP rather than a clean result, so a
run over nothing can never be mistaken for a run that found nothing wrong.
The chapter gates of issue #6 (numbers in prose, notebook freshness, source
notes) are added to this runner by that issue.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SOURCES = ROOT / "src"
MARKERS = ("[PENDING", "[FILL")


def sources() -> list[Path]:
    """Every chapter and page source that ships, in a stable order."""
    if not SOURCES.is_dir():
        return []
    return sorted(SOURCES.rglob("*.qmd"))


def placeholder_gate(docs: list[Path]) -> int:
    rc = 0
    for marker in MARKERS:
        where = [f"{d.relative_to(ROOT)}:{i}" for d in docs
                 for i, line in enumerate(d.read_text().splitlines(), 1)
                 if marker in line]
        if where:
            print(f"checks --publish: {len(where)} {marker}] placeholder(s) "
                  f"remain -> fail. {', '.join(where[:6])}", file=sys.stderr)
            rc = 1
    if rc == 0:
        print(f"PASS placeholders: none of {', '.join(m + ']' for m in MARKERS)} "
              f"in {len(docs)} source(s)")
    return rc


def main(argv: list[str]) -> int:
    publish = "--publish" in argv
    docs = sources()
    rc = 0
    if docs:
        rc |= subprocess.call([sys.executable, str(HERE / "style.py"),
                               *map(str, docs)])
    else:
        print("SKIP style (no chapter source under src/ yet)", flush=True)
    rc |= subprocess.call([sys.executable, str(HERE / "references.py"),
                           *map(str, docs)])
    if publish:
        if docs:
            rc |= placeholder_gate(docs)
        else:
            print("SKIP placeholders (no chapter source under src/ yet)")
    return 1 if rc else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
