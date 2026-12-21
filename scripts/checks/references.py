"""Gate: the bibliography is well formed and matches what the prose cites.

Usage:  python scripts/checks/references.py [references.bib] [src/chNN-slug.qmd ...]
        (default: references.bib at the root and every src/*.qmd)

The chapters cite in Pandoc syntax: [@key], [@key, p. 3], [see @a; @b],
@key in running text, and [-@key]. A Quarto cross-reference such as
@fig-growth or @sec-intro is not a citation and is not counted. Code cells,
inline code, link addresses and HTML comments are not read. `nocite: "@*"` in
the front matter of a chapter counts every entry as cited.

A bibliography is where an AI-assisted draft fails quietly. A citation that
compiles can still name an entry that does not exist, and an entry that renders
can still carry an identifier nobody can resolve. This gate reads
`references.bib` directly, rather than trusting a rendered PDF, and reports:

  R1  a required field is missing for the entry type
  R2  a DOI that is not bare, or that does not look like a DOI at all
  R3  a key cited in the prose but not defined in the bibliography
  R4  the same key defined twice

  W1  an entry defined in the bibliography that nothing cites
  W2  a key that does not look like firstauthorYYYY
  W3  a trailing comma before the closing brace of an entry

Exit 1 on any R; the W tier reports and exits 0. The split is deliberate. An R
is something a reader cannot resolve, so it blocks a merge. A W is a house
convention, and BibTeX itself accepts a trailing comma, so it informs a human
rather than stopping the work. Move a rule across the line by editing the sets
below, not by silencing the output.

Resolving the identifier is still the human step. A correct render proves
nothing about the entry that produced it.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qmd  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
BIB = ROOT / "references.bib"
SOURCES = ROOT / "src"

# Fields every entry of a type must carry.
REQUIRED = {
    "article": ("author", "title", "journal", "year"),
    "book": ("author", "title", "publisher", "year"),
    "incollection": ("author", "title", "booktitle", "publisher", "year"),
    "inbook": ("author", "title", "publisher", "year"),
    "inproceedings": ("author", "title", "booktitle", "year"),
    "techreport": ("author", "title", "institution", "year"),
    "phdthesis": ("author", "title", "school", "year"),
    "mastersthesis": ("author", "title", "school", "year"),
    "unpublished": ("author", "title", "note"),
    "misc": ("title", "year"),
}
# Types that must carry at least one of a set of fields. A @misc entry without
# a howpublished or a note tells a reader nothing about where the thing is.
ONE_OF = {"misc": ("howpublished", "note", "url", "doi")}

# A bare DOI: no scheme, no doi.org, no "doi:" prefix.
DOI_SHAPE = re.compile(r"^10\.\d{4,9}/\S+$")
DOI_DRESSED = re.compile(r"^(?:https?://|doi:|dx\.doi\.org|doi\.org)", re.I)
# The house key convention: a lowercase first-author surname, a four-digit
# year, and an optional letter that separates two papers from the same year.
KEY_SHAPE = re.compile(r"^[a-z]+\d{4}[a-z]?$")

ENTRY_START = re.compile(r"@([A-Za-z]+)\s*\{\s*([^,\s}]*)\s*,", re.M)
FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
NOCITE_ALL = re.compile(r"^nocite:.*?@\*", re.M | re.S)
NOT_PROSE = re.compile(r"^(```|~~~).*?^\1[^\n]*$|<!--.*?-->", re.M | re.S)


def brace_body(text: str, open_at: int) -> tuple[str, int]:
    """Return the balanced body that starts at the brace `open_at`.

    BibTeX values nest braces, so a scan for the next "}" finds the wrong one
    as soon as an entry protects a proper noun as {Penn World Table}."""
    depth = 0
    for i in range(open_at, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[open_at + 1:i], i
    return text[open_at + 1:], len(text)


def split_fields(body: str) -> tuple[list[tuple[str, str]], bool]:
    """Split an entry body into (name, value) pairs at top-level commas.

    Returns the pairs and whether a trailing comma preceded the closing brace.
    Commas inside braces or quotes belong to a value, not to the field list."""
    chunks, depth, quoted, buf = [], 0, False, []
    for ch in body:
        if ch == '"' and depth == 0:
            quoted = not quoted
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        if ch == "," and depth == 0 and not quoted:
            chunks.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    chunks.append("".join(buf))
    trailing = chunks[-1].strip() == "" and len(chunks) > 1
    pairs = []
    for chunk in chunks:
        if "=" not in chunk:
            continue
        name, value = chunk.split("=", 1)
        pairs.append((name.strip().lower(), value.strip().strip(",").strip()))
    return pairs, trailing


def unwrap(value: str) -> str:
    v = value.strip()
    while len(v) >= 2 and ((v[0] == "{" and v[-1] == "}")
                           or (v[0] == '"' and v[-1] == '"')):
        v = v[1:-1].strip()
    return v


def parse_bib(text: str):
    """Yield (lineno, type, key, fields, trailing_comma) for each entry."""
    for m in ENTRY_START.finditer(text):
        kind = m.group(1).lower()
        if kind in ("string", "comment", "preamble"):
            continue
        open_at = text.index("{", m.start())
        body, _ = brace_body(text, open_at)
        # Drop the key, which sits before the first top-level comma.
        _, _, rest = body.partition(",")
        pairs, trailing = split_fields(rest)
        fields = {n: unwrap(v) for n, v in pairs}
        yield text.count("\n", 0, m.start()) + 1, kind, m.group(2), fields, trailing


def cited_keys(docs: list[Path]) -> tuple[set[str], bool]:
    """Every key cited across the chapter sources, and whether nocite @* appeared."""
    keys: set[str] = set()
    star = False
    for doc in docs:
        text = doc.read_text()
        front = FRONT_MATTER.match(text)
        if front:
            star = star or bool(NOCITE_ALL.search(front.group(1)))
            text = text[front.end():]
        keys.update(qmd.citation_keys(NOT_PROSE.sub(" ", text)))
    return keys, star


def main(argv: list[str]) -> int:
    args = [Path(a) for a in argv]
    bib = next((a for a in args if a.suffix == ".bib"), BIB)
    docs = [a for a in args if a.suffix == ".qmd"]
    if not docs:
        docs = sorted(SOURCES.glob("*.qmd")) if SOURCES.is_dir() else []
    docs = [d for d in docs if d.exists()]

    if not bib.exists():
        # An unconfigured gate must never look like a satisfied one.
        print(f"SKIP references ({bib.name} not present)")
        return 0

    text = bib.read_text()
    errors = warnings = 0
    defined: dict[str, int] = {}

    for lineno, kind, key, fields, trailing in parse_bib(text):
        where = f"{bib.name}:{lineno}"
        if key in defined:
            print(f"{where}: R4 key {key} is already defined at line "
                  f"{defined[key]}")
            errors += 1
        else:
            defined[key] = lineno
        for field in REQUIRED.get(kind, ()):
            if not fields.get(field):
                print(f"{where}: R1 @{kind}{{{key}}} is missing {field}")
                errors += 1
        options = ONE_OF.get(kind, ())
        if options and not any(fields.get(f) for f in options):
            print(f"{where}: R1 @{kind}{{{key}}} needs one of "
                  f"{' / '.join(options)}")
            errors += 1
        doi = fields.get("doi", "")
        if doi:
            if DOI_DRESSED.match(doi):
                print(f"{where}: R2 {key} carries a dressed DOI ({doi}); "
                      f"record it bare, as 10.xxxx/yyyy")
                errors += 1
            elif not DOI_SHAPE.match(doi):
                print(f"{where}: R2 {key} has a DOI that does not parse "
                      f"({doi})")
                errors += 1
        if not KEY_SHAPE.match(key):
            print(f"{where}: W2 key {key} does not look like firstauthorYYYY")
            warnings += 1
        if trailing:
            print(f"{where}: W3 entry {key} ends with a comma before its "
                  f"closing brace")
            warnings += 1

    if not docs:
        # No chapter may be written yet. Say so rather than reporting a
        # cross-check that never ran as a clean one.
        print("SKIP citation cross-check (no chapter source under src/)")
    else:
        cited, star = cited_keys(docs)
        for key in sorted(cited - set(defined)):
            print(f"{bib.name}: R3 {key} is cited but not defined")
            errors += 1
        if not star:
            for key in sorted(set(defined) - cited):
                print(f"{bib.name}:{defined[key]}: W1 {key} is defined but "
                      f"never cited")
                warnings += 1

    print(f"references: {len(defined)} entries, {errors} errors, "
          f"{warnings} warnings.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
