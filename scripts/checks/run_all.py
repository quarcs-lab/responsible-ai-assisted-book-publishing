"""Run every prose check on the shipped documents.

    python scripts/checks/run_all.py                 report; exit 1 on hard violations
    python scripts/checks/run_all.py --submission    additionally enforce the
                                                     journal limits in config.JOURNAL

The default run is the one CI runs on every push: style rules, inlined-number
provenance, and the bibliography. `--submission` adds the gates that only matter
when the paper is about to leave the building: no [PENDING] or [FILL] marker
survives, and every ceiling in `code/config.py::JOURNAL` is respected.

EVERY VALUE IN config.JOURNAL IS None BY DESIGN. A template cannot know which
journal a project targets, and inventing a ceiling would be worse than having
none: the run would look clean while measuring nothing. So a gate whose ceiling
is None prints `SKIP <gate> (no ceiling configured)` and, where it can, still
reports what it measured. An unconfigured gate must never look like a satisfied
one, which is why the summary counts skips separately and says so out loud.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
DOCS = ["manuscript.tex", "appendix.tex"]


# --------------------------------------------------------------------------- #
# Measurements. Each returns (value, note); a None value means "not measured".
# --------------------------------------------------------------------------- #
def visible_text(tex: str) -> str:
    """Drop comments and macro names, keep the words a reader sees."""
    t = re.sub(r"(?<!\\)%.*$", "", tex, flags=re.M)
    t = re.sub(r"\\(?:cite[tp]?|citealt|citeauthor|ref|eqref|label)\s*"
               r"(?:\[[^\]]*\])*\{[^}]*\}", " CITE ", t)
    t = re.sub(r"\$[^$]*\$", " MATH ", t)
    t = re.sub(r"\\[A-Za-z]+\*?(?:\[[^\]]*\])?", " ", t)
    return t.replace("{", " ").replace("}", " ")


def read_doc(name: str) -> str | None:
    path = ROOT / name
    return path.read_text() if path.exists() else None


def measure_body_words(cfg) -> tuple[int | None, str]:
    """Body prose, Introduction through Conclusions.

    texcount treats table and figure environments as floats, so their captions
    and notes are already excluded; the declaration sections are excluded here.
    texcount also expands nothing, so a number that lives in a macro is counted
    as one word either way."""
    if read_doc("manuscript.tex") is None:
        return None, "manuscript.tex not present"
    try:
        out = subprocess.run(
            ["texcount", "-inc", "-sub=subsection", "manuscript.tex"],
            capture_output=True, text=True, cwd=ROOT).stdout
    except FileNotFoundError:
        return None, "texcount is not installed"
    rows = re.findall(
        r"^\s*(\d+)\+\d+\+\d+ \([^)]*\) (?:Section|Subsection): (.*)$",
        out, re.M)
    if not rows:
        return None, "texcount reported no sections"
    return sum(int(n) for n, title in rows
               if not title.startswith(cfg.DECLARATION_PREFIXES)), "texcount"


def measure_abstract_words(cfg) -> tuple[int | None, str]:
    text = read_doc("manuscript.tex")
    if text is None:
        return None, "manuscript.tex not present"
    m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", text, re.S)
    if not m:
        return None, "no abstract environment found"
    return len(visible_text(m.group(1)).split()), "word split"


def measure_keywords(cfg) -> tuple[int | None, str]:
    text = read_doc("manuscript.tex")
    if text is None:
        return None, "manuscript.tex not present"
    m = re.search(r"\\begin\{keyword\}(.*?)\\end\{keyword\}", text, re.S)
    if m:
        return len([k for k in re.split(r"\\sep", m.group(1)) if k.strip()]), \
            "keyword environment"
    m = re.search(r"\\keywords\{(.*?)\}", text, re.S)
    if m:
        return len([k for k in m.group(1).split(",") if k.strip()]), \
            "keywords macro"
    return None, "no keywords found"


def measure_jel(cfg) -> tuple[int | None, str]:
    text = read_doc("manuscript.tex")
    if text is None:
        return None, "manuscript.tex not present"
    for line in text.splitlines():
        if "JEL" in line:
            codes = re.findall(r"\b[A-Z]\d{2}\b", line)
            if codes:
                return len(codes), "JEL line"
    return None, "no JEL codes found"


def measure_exhibits(cfg) -> tuple[int | None, str]:
    text = read_doc("manuscript.tex")
    if text is None:
        return None, "manuscript.tex not present"
    n = len(re.findall(r"\\begin\{(?:table|figure)\*?\}", text))
    return n, "table and figure environments in manuscript.tex"


def measure_highlight_chars(cfg) -> tuple[int | None, str]:
    """The longest highlight, in characters. Journals cap each bullet."""
    for name in ("highlights.txt", "highlights.tex"):
        path = ROOT / name
        if path.exists():
            lines = [ln.strip() for ln in path.read_text().splitlines()
                     if ln.strip() and not ln.strip().startswith("%")]
            if lines:
                return max(len(ln) for ln in lines), name
    return None, "no highlights file"


# key in config.JOURNAL, label, measurement, soft
GATES = (
    ("body_words", "body prose words", measure_body_words, True),
    ("abstract_words", "abstract words", measure_abstract_words, False),
    ("keywords_max", "keywords", measure_keywords, False),
    ("jel_max", "JEL codes", measure_jel, False),
    ("exhibits_max", "exhibits", measure_exhibits, False),
    ("highlight_chars", "characters per highlight", measure_highlight_chars,
     False),
)


def journal_gates() -> int:
    """Enforce config.JOURNAL. Returns a process return code."""
    sys.path.insert(0, str(ROOT / "code"))
    try:
        import config
    except Exception as exc:  # pragma: no cover - environment failure
        print(f"checks --submission: cannot import code/config.py ({exc}) -> "
              f"journal gates not checked", file=sys.stderr)
        return 1

    name = config.JOURNAL.get("name") or "no journal configured"
    # stdout is block-buffered when piped while stderr is not, so every
    # stdout line here is flushed: a FAIL must appear next to the gate it
    # belongs to, not above the whole block.
    print(f"\njournal gates ({name}):", flush=True)
    rc = checked = skipped = 0
    for key, label, measure, soft in GATES:
        ceiling = config.JOURNAL.get(key)
        value, note = measure(config)
        if ceiling is None:
            seen = f"measured {value}" if value is not None else note
            print(f"  SKIP {key} (no ceiling configured); {seen}", flush=True)
            skipped += 1
            continue
        if value is None:
            # Measured nothing, so the gate cannot pass. It either warns (a
            # missing external tool) or fails (a missing part of the paper).
            print(f"  {'WARN' if soft else 'FAIL'} {key}: not measured "
                  f"({note}); ceiling {ceiling} unverified",
                  file=sys.stderr)
            rc |= 0 if soft else 1
            continue
        checked += 1
        if value > ceiling:
            print(f"  FAIL {key}: {value:,} {label}, over the {ceiling:,} "
                  f"ceiling", file=sys.stderr)
            rc = 1
        else:
            print(f"  PASS {key}: {value:,} of {ceiling:,} {label}",
                  flush=True)
    print(f"  {checked} gate(s) checked, {skipped} skipped. "
          f"A skipped gate is not a passed gate: fill in JOURNAL in "
          f"code/config.py to arm it.", flush=True)
    return rc


def placeholder_gate() -> int:
    rc = 0
    for marker in ("[PENDING", "[FILL"):
        where = [f"{d}:{i}" for d in DOCS if (ROOT / d).exists()
                 for i, line in enumerate((ROOT / d).read_text().splitlines(), 1)
                 if marker in line]
        if where:
            print(f"checks --submission: {len(where)} {marker}] placeholder(s) "
                  f"remain -> fail. {', '.join(where[:6])}", file=sys.stderr)
            rc = 1
    return rc


def main(argv: list[str]) -> int:
    submission = "--submission" in argv
    docs = [str(ROOT / d) for d in DOCS if (ROOT / d).exists()]
    rc = 0
    if docs:
        rc |= subprocess.call([sys.executable, str(HERE / "style.py"), *docs])
        # A shipped .tex may carry literal numbers rather than estimates.tex
        # macros; this gate takes over what macro expansion guarantees.
        rc |= subprocess.call([sys.executable, str(HERE / "inlined_numbers.py"),
                               *docs])
    else:
        # The documents are written later than the pipeline. Skipping is
        # honest; reporting a clean run over nothing would not be.
        print("SKIP style and inlined-number checks (no .tex document found)")
    rc |= subprocess.call([sys.executable, str(HERE / "references.py"), *docs])
    if submission:
        rc |= placeholder_gate()
        rc |= journal_gates()
    return 1 if rc else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
