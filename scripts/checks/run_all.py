"""Run every prose and notebook gate on the book that ships.

    python scripts/checks/run_all.py              report; exit 1 on hard violations
    python scripts/checks/run_all.py --publish    additionally fail on any [PENDING]
                                                  or [FILL] marker left in a source

The default run is the one CI runs on every push, over every chapter source
under src/ and every committed notebook, without executing anything:

  style.py          the hard rules of the house style on chapter prose
  prose_numbers.py  no number typed into prose by hand
  references.py     the bibliography is well formed and matches the citations
  notebooks.py      every chapter has a notebook that ran cleanly and is fresh
  source_notes.py   the copyright guard: every figure credits the source
  text_overlap.py   the copyright guard: no long run of the source text
  data_notes.py     every chapter data folder has notes that name each file
  quizzes.py        every quiz bank is valid, its fact-check passes, and its
                    chapter links it
  slides.py         every lecture deck would build, holds no code, and shows
                    only numbers its notebook holds
  apps.py           every app page would build and shows only numbers its
                    notebook or its chart holds, and a chapter that links one
                    has it

The two guard gates run only when `companion_guard.enabled` is true in
book.yml. `--publish` adds the gate that only matters when the book is about to
leave the building: no placeholder survives in a page a reader would see.

AN UNCONFIGURED GATE MUST NEVER LOOK LIKE A SATISFIED ONE. A gate with nothing
to read prints SKIP rather than a clean result, so a run over nothing can never
be mistaken for a run that found nothing wrong.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SOURCES = ROOT / "src"
MARKERS = ("[PENDING", "[FILL")
GATES = ("style.py", "prose_numbers.py", "references.py", "notebooks.py",
         "source_notes.py", "text_overlap.py", "data_notes.py", "quizzes.py", "slides.py", "apps.py")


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
    unknown = [a for a in argv if a != "--publish"]
    if unknown:
        print(f"unknown option(s): {' '.join(unknown)}", file=sys.stderr)
        print("usage: run_all.py [--publish]", file=sys.stderr)
        return 2
    rc = 0
    for gate in GATES:
        print(f"--- {gate}", flush=True)
        rc |= subprocess.call([sys.executable, str(HERE / gate)])
    if "--publish" in argv:
        docs = sources()
        if docs:
            rc |= placeholder_gate(docs)
        else:
            print("SKIP placeholders (no chapter source under src/ yet)")
    return 1 if rc else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
