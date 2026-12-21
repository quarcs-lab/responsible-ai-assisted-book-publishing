"""Prose linter for the hard writing rules, plus soft tripwires.

Usage:  python scripts/checks/style.py manuscript.tex [appendix.tex ...]

Hard rules checked (exit 1 on violation):
  H1  one sentence per physical line
  H2  no em dashes (U+2014 or " -- ") in prose
  H3  no contractions
  H4  no possessive apostrophe on a common noun (whitelist: fixed statistical
      terms and proper-noun-looking words)
  H5  every paragraph has at least three sentences

Warnings (reported, exit 0):
  W1  sentence longer than 30 words
  W2  decimal number typed in prose (potential hand-typed result; a cited
      constant belongs in a \\cite'd sentence, and a code-derived number on a
      line annotated `% src:` is exempt because
      scripts/checks/inlined_numbers.py verifies it against
      tables/estimates.tex)
  W3  count of [PENDING] placeholders (must reach zero before submission)

The checker is a heuristic: it flags candidates for a human to confirm, and a
clean run is necessary, not sufficient. A named human still reads the prose.

Two passes run over each file, because the rules ask two different questions.
The line pass (`prose_lines`) asks what a single line says, so it drops blank
lines and structural macros. The paragraph pass (`paragraphs`) asks where one
block of prose starts and stops, so it must see the blank lines and the
environment boundaries that the line pass throws away.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ABBREV = ("et al.", "e.g.", "i.e.", "vs.", "cf.", "Fig.", "No.", "St.",
          "approx.", "Eq.", "Sec.")
CONTRACTIONS = re.compile(
    r"\b(?:doesn't|don't|isn't|aren't|can't|cannot's|won't|wouldn't|it's|"
    r"that's|there's|we're|we've|they're|hasn't|haven't|didn't|couldn't|"
    r"shouldn't|let's|what's|who's)\b", re.IGNORECASE)
POSSESSIVE_OK = ("Moran", "Student", "Pearson", "Spearman", "Kendall")
SKIP_ENVS = ("tabular", "equation", "align", "verbatim", "thebibliography")
# Provenance comment written by code/tools/inline_estimates.py; see W2 below.
SRC_TAG = "% src: "

# Minimum sentences in a paragraph, and the escape hatch that waives it.
MIN_SENTENCES = 3
ALLOW_SHORT = re.compile(r"%\s*style:\s*allow-short-paragraph\b(.*)$")

# Lines whose content is structure rather than prose. They are skipped by the
# line pass and end a paragraph in the paragraph pass.
STRUCTURAL = re.compile(
    r"^\s*\\(?:input|includegraphics|label|bibliography|bibliographystyle|"
    r"section|subsection|subsubsection|paragraph|appendix|newpage|clearpage|"
    r"maketitle|tableofcontents|renewcommand|newcommand|setcounter|vspace|"
    r"hspace|centering|"
    # layout commands whose arguments are lengths and factors, not prose:
    # \linespread{1.1} is not a hand-typed result
    r"linespread|selectfont|newlength|setlength|captionof|"
    # journal frontmatter metadata: machine-readable fields, not prose. An
    # email address or an address line carries periods that H1 would read as
    # sentence ends.
    r"ead|author|affiliation|address|cortext|corref|fntext|journal|thanks|"
    r"title|date|keywords|JEL|sep)(?![A-Za-z])")

# Environments whose contents are not prose paragraphs. The block of text that
# runs into one of these is a lead-in, not a paragraph, so H5 does not judge it.
SUPPRESS_ENVS = {
    "table", "figure", "tabular", "tabularx", "longtable", "threeparttable",
    "itemize", "enumerate", "description", "verbatim", "lstlisting", "minted",
    "thebibliography", "tikzpicture", "keyword", "highlights", "quote",
    "quotation", "frontmatter", "adjustbox", "subfigure", "center",
}
# Display math interrupts a paragraph on the page but not in the argument, so
# it is transparent to H5: the sentences on either side belong to one paragraph.
MATH_ENVS = {
    "equation", "align", "displaymath", "gather", "multline", "eqnarray",
    "split", "aligned", "cases", "array",
}
# Environment boundaries and the \[ \] display-math pair, in one scan so that a
# line carrying both is read left to right.
ENV_TOKEN = re.compile(r"\\(begin|end)\{([A-Za-z]+\*?)\}|(\\\[)|(\\\])")

# A macro invocation with its optional and braced arguments. Removing every one
# of these leaves the words a reader sees, which is how the paragraph pass
# recognises a line such as \counterwithin*{table}{section} as machinery rather
# than prose. STRUCTURAL cannot list every such macro, and the one it does not
# list is the one that silently becomes a zero-sentence paragraph.
MACRO_CALL = re.compile(
    r"\\[A-Za-z]+\*?(?:\[[^\]]*\])?(?:\{[^{}]*\})*|\\[^A-Za-z]")

SECTION = re.compile(r"^\s*\\(?:sub)*section\*?\s*(?:\[[^\]]*\])?\{(.*?)\}")

# Sections a journal mandates rather than the authors writing them. A funding
# statement is one sentence by convention, so H5 does not judge it. The list is
# read from code/config.py so the repository states it once; the fallback keeps
# this linter runnable on its own, without the analysis environment.
try:  # pragma: no cover - exercised by whichever environment is present
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "code"))
    from config import DECLARATION_PREFIXES  # noqa: E402
except Exception:
    DECLARATION_PREFIXES = ("Funding", "Declaration", "Data availability",
                            "Acknowledgements")


def prose_lines(path: Path):
    """Yield (lineno, text, raw) for prose lines: body text outside skip-envs.

    `text` is comment-free; `raw` is kept because the provenance comments of
    CLAUDE.md §8 (`% src: ...`) are what tells W2 which decimals are
    code-derived."""
    in_doc = False
    depth = 0
    for i, raw in enumerate(path.read_text().splitlines(), 1):
        line = re.sub(r"(?<!\\)%.*$", "", raw).rstrip()
        if "\\begin{document}" in line:
            in_doc = True
            continue
        if not in_doc:
            continue
        for env in SKIP_ENVS:
            if f"\\begin{{{env}}}" in line:
                depth += 1
            if f"\\end{{{env}}}" in line:
                depth = max(0, depth - 1)
        if depth or not line.strip():
            continue
        if (STRUCTURAL.match(line)
                or re.match(r"^\s*\\(?:begin|end|item\b|tablenotes\{?$)",
                            line.strip())):
            # captions and tablenotes with inline text still get checked below
            if not line.strip().startswith(("\\caption", "\\tablenotes")):
                continue
        yield i, line, raw


def strip_markup(text: str) -> str:
    text = re.sub(r"\$[^$]*\$", " MATH ", text)
    text = re.sub(r"\\(?:cite[tp]?|ref|eqref|label)\{[^}]*\}", " REF ", text)
    text = re.sub(r"\\[A-Za-z]+\*?(?:\[[^\]]*\])?", " MACRO ", text)
    return re.sub(r"[{}]", " ", text)


def protect_abbrev(text: str) -> str:
    """Hide the periods of known abbreviations from the sentence splitter."""
    for a in ABBREV:
        text = text.replace(a, a.replace(".", "\u2024"))
    return text


def count_sentences(text: str) -> int:
    """Count sentence terminators in already-stripped, abbreviation-safe text.

    A period only ends a sentence when whitespace or the end of the text
    follows it, so the decimal point of 0.55 is not counted."""
    return len(re.findall(r"[.!?][\"')\]]*(?=\s|$)", text))


def has_words(line: str) -> bool:
    """Does the line say anything, once its macro machinery is removed?"""
    bare = MACRO_CALL.sub(" ", re.sub(r"\$[^$]*\$", " x ", line))
    return bool(re.search(r"[A-Za-z]", bare.replace("{", " ").replace("}", " ")))


def paragraphs(path: Path):
    """Yield (start_lineno, prose_lines, raw_lines, section) per paragraph.

    A paragraph is a run of consecutive prose lines. It ends at a blank line,
    at a structural macro, at an environment boundary, or at the end of the
    document. A whole-line comment does not end it, so an annotation written
    above a sentence cannot silently split the paragraph in two. `section` is
    the heading the paragraph sits under, which is how H5 stands down inside a
    journal-mandated declaration."""
    blocks: list[tuple[int, list[str], list[str], str]] = []
    block: list[str] = []
    raws: list[str] = []
    pending: list[str] = []
    start = 0
    section = ""

    def flush(check: bool) -> None:
        nonlocal block, raws, pending, start
        if block and check:
            blocks.append((start, block, raws, section))
        block, raws, pending, start = [], [], [], 0

    in_doc = False
    suppress = 0
    math = 0
    for i, raw in enumerate(path.read_text().splitlines(), 1):
        if not in_doc:
            in_doc = "\\begin{document}" in raw
            continue
        stripped = raw.strip()
        if stripped.startswith("%"):
            # A comment line is not a paragraph break. Keep it with the block,
            # or hold it for the block it introduces, so that
            # `% style: allow-short-paragraph` can sit on its own line above
            # the paragraph it waives.
            (raws if block else pending).append(raw)
            continue
        line = re.sub(r"(?<!\\)%.*$", "", raw).rstrip()
        if "\\end{document}" in line:
            flush(check=True)
            break
        tokens = list(ENV_TOKEN.finditer(line))
        for m in tokens:
            if m.group(3) or m.group(4):
                # \[ ... \] is display math: transparent, like the equation
                # environments, so it does not break the paragraph around it.
                math = math + 1 if m.group(3) else max(0, math - 1)
                continue
            kind, name = m.group(1), m.group(2).rstrip("*")
            if name in SUPPRESS_ENVS:
                if kind == "begin":
                    if not suppress and not math:
                        # The text running into a float or a list is a lead-in,
                        # not a paragraph of its own, so it is not judged.
                        flush(check=False)
                    suppress += 1
                else:
                    suppress = max(0, suppress - 1)
            elif name in MATH_ENVS:
                math = math + 1 if kind == "begin" else max(0, math - 1)
            elif not suppress and not math:
                flush(check=True)
        if suppress or math or tokens:
            continue
        if not line.strip():
            flush(check=True)
            continue
        heading = SECTION.match(line)
        if heading:
            section = heading.group(1)
        if (heading or STRUCTURAL.match(line)
                or re.match(r"^\s*\\item\b", line) or not has_words(line)):
            flush(check=True)
            continue
        if not block:
            start = i
            raws.extend(pending)
            pending = []
        block.append(line)
        raws.append(raw)
    flush(check=True)
    return blocks


def check_paragraphs(path: Path) -> int:
    """H5: every paragraph carries a topic sentence, support, and a close."""
    hard = 0
    for start, lines, raws, section in paragraphs(path):
        text = protect_abbrev(strip_markup(" ".join(lines)))
        n = count_sentences(text)
        if n >= MIN_SENTENCES:
            continue
        if section.startswith(DECLARATION_PREFIXES):
            # A funding statement or a competing-interest statement is one
            # sentence because the journal writes it that way.
            continue
        waiver = None
        for raw in raws:
            m = ALLOW_SHORT.search(raw)
            if m:
                waiver = m.group(1).strip()
                break
        if waiver:
            continue
        if waiver == "":
            print(f"{path.name}:{start}: H5 allow-short-paragraph carries no "
                  f"reason, so the waiver does not apply")
            hard += 1
            continue
        print(f"{path.name}:{start}: H5 paragraph has {n} sentence(s) on "
              f"{len(lines)} line(s), minimum is {MIN_SENTENCES}")
        hard += 1
    return hard


def check_file(path: Path) -> tuple[int, int]:
    hard, warn = 0, 0
    for ln, line, raw in prose_lines(path):
        plain = strip_markup(line)
        probe = protect_abbrev(plain)
        if re.search(r"[.!?]['\")]*\s+[A-Z(]", probe.rstrip()[:-1]
                     if probe.rstrip() else probe):
            print(f"{path.name}:{ln}: H1 two sentences on one line")
            hard += 1
        if "\u2014" in line or re.search(r"\s--\s", line):
            print(f"{path.name}:{ln}: H2 em dash in prose")
            hard += 1
        if CONTRACTIONS.search(plain):
            print(f"{path.name}:{ln}: H3 contraction")
            hard += 1
        for m in re.finditer(r"([A-Za-z]+)'s\s", plain):
            w = m.group(1)
            if w[0].islower() and w not in POSSESSIVE_OK:
                print(f"{path.name}:{ln}: H4 possessive on common noun "
                      f"({w}'s)")
                hard += 1
        words = len(probe.split())
        if words > 30 and probe.count("\u2024") == 0:
            print(f"{path.name}:{ln}: W1 sentence has {words} words")
            warn += 1
        # Exempt only the values a `% src:` comment vouches for: those come
        # from this repository's code and are verified against
        # tables/estimates.tex by checks/inlined_numbers.py. Any other decimal
        # on the same line, such as a cited dataset version, still warns, which
        # is where a hand-typed result would now show up. W2 matches the digits
        # only, so a negative estimate is vouched for by its unsigned form too.
        recorded = (re.findall(r"=([^,\s]+)", raw[raw.find(SRC_TAG):])
                    if SRC_TAG in raw else [])
        vouched = {v.lstrip("-") for v in recorded} | set(recorded)
        for m in re.finditer(r"(?<![\w.])\d+\.\d+(?![\w.])", plain):
            if m.group(0) in vouched:
                continue
            print(f"{path.name}:{ln}: W2 decimal typed in prose: {m.group(0)}")
            warn += 1
    hard += check_paragraphs(path)
    # Count placeholders in what LaTeX will typeset, not in what documents the
    # convention. The header of every manuscript in this template explains the
    # [PENDING] notation to whoever edits it next, and counting that comment as
    # an instance made the gate report a blocker that did not exist. A gate
    # that cries wolf is a gate people learn to ignore.
    pend = sum(line.split("%", 1)[0].count("[PENDING")
               for line in path.read_text().splitlines()
               if not line.lstrip().startswith("%"))
    if pend:
        print(f"{path.name}: W3 {pend} [PENDING] placeholders remain")
        warn += pend
    return hard, warn


def main(argv: list[str]) -> int:
    # Every argument is a file. An argument that looks like an option is
    # reported as one, because "--section: missing" reads as a missing FILE and
    # sends the reader looking for a path that was never meant to exist.
    flags = [a for a in argv if a.startswith("-")]
    if flags:
        print(f"unknown option(s): {' '.join(flags)}", file=sys.stderr)
        print("usage: style.py [FILE ...]   (default: manuscript.tex)",
              file=sys.stderr)
        return 2

    files = [Path(a) for a in argv] or [Path("manuscript.tex")]
    hard = warn = 0
    for f in files:
        if not f.exists():
            print(f"{f}: missing", file=sys.stderr)
            return 2
        h, w = check_file(f)
        hard += h
        warn += w
    print(f"style check: {hard} hard violations, {warn} warnings.")
    return 1 if hard else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
