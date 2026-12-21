"""Read the prose of a chapter source (Quarto Markdown) for the prose gates.

The gates ask what the prose of a chapter says, so this module removes what is
not prose and remembers where each line sits:

  skipped      YAML front matter, code fences (```), display math ($$), HTML
               comments, raw HTML lines, tables, images and badge lines,
               Quarto shortcodes, horizontal rules, and a line made only of
               links (a row of badges or buttons)
  headings     yielded with kind "heading": the numbers gate reads them, the
               style gate does not
  prose        every other line, with its inline markup reduced to words:
               `code` -> CODE, $math$ -> MATH, [@key] -> CITE, [text](url) ->
               text, bold and italic markers removed. A bold run-in head
               that opens a line (**The question.** or **Problem 3: Title.**)
               is kept apart, because it is a label and not a sentence.

Each prose line has a kind, which decides whether the three-sentence rule of
the house style applies to the paragraph it belongs to:

  para         ordinary prose: the rule applies
  list         a list item and its continuation lines
  callout      a line inside a ::: div (a callout box, a folded box)
  details      a line inside <details> (a hint or a solution)
  quote        a block quotation

A paragraph of kind para is also exempt when it is a source note (it starts
**Source), a "Your turn" prompt (it starts **Your turn, or sits under a
heading "Your turn"), a practice problem (it starts **Problem, or sits in the
section "Practice problems"), or a lead-in: a paragraph that ends with a colon, or that
runs straight into a code cell, a list, a table, an image or a callout. Display
math does not end a paragraph, so an equation does not split the argument
around it.

A comment `<!-- style: allow-short-paragraph REASON -->` on the line before a
paragraph waives the rule for it, and the reason is required.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

LIST_ITEM = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
LINKS_ONLY = re.compile(r"(?:\[[^\]]*\]\([^)]*\)\s*)+")
RUN_IN = re.compile(r"^\*\*([^*]+?[.:!?])\*\*\s*")
WAIVER = re.compile(r"<!--\s*style:\s*allow-short-paragraph\b(.*?)-->")
# A Pandoc citation key: @key or -@key, with internal punctuation allowed.
# Quarto uses the same @ for a cross-reference (@fig-growth, @sec-intro),
# which is not a citation and must never count as one.
CITE_KEY = re.compile(r"(?<![\w.@/])-?@([A-Za-z0-9_](?:[\w:.#$%&+?<>~/-]*\w)?)")
CROSSREF = re.compile(r"^(?:fig|tbl|lst|tip|nte|wrn|imp|cau|thm|lem|cor|prp|cnj|def|exm|exr|"
                      r"sol|rem|eq|sec)-")
BRACKET = re.compile(r"\[[^\[\]]*\]")
HTML_LINE = re.compile(r"^\s*</?(?:a|img|div|span|br|p|figure|figcaption|iframe|video|audio|source|"
                       r"table|tr|td|th|summary|center|hr|section|button|script|style)\b[^>]*>.*$", re.I)


@dataclass
class Line:
    n: int          # line number, from 1
    raw: str        # the line as written
    text: str       # the prose, markup reduced to words, without its run-in head
    kind: str       # para, list, callout, details, quote or heading
    head: str = ""  # a bold run-in head that opens the line, such as **The question.**

    @property
    def full(self) -> str:
        """Everything the line says, its run-in head included."""
        return f"{self.head} {self.text}".strip()


@dataclass
class Paragraph:
    lines: list[Line] = field(default_factory=list)
    kind: str = "para"
    followed_by: str = "end"
    waiver: str | None = None     # None: no waiver; "": a waiver without a reason
    heading: str = ""             # the last heading above it
    section: str = ""             # the last `## ` heading above it

    @property
    def text(self) -> str:
        return " ".join(line.text for line in self.lines)

    def exempt(self) -> str:
        """Why the three-sentence rule does not apply, or ''."""
        if self.kind != "para":
            return {"list": "a list", "callout": "a callout", "details": "a hint or solution",
                    "quote": "a quotation"}.get(self.kind, self.kind)
        first = self.lines[0].raw.lstrip()
        if first.startswith("**Source"):
            return "a source note"
        if first.startswith("**Your turn") or self.heading.lower().rstrip(".:") == "your turn":
            return "a Your turn prompt"
        if first.startswith("**Problem") or self.section.lower() == "practice problems":
            return "a practice problem"
        if self.lines[-1].raw.rstrip().endswith(":"):
            return "a lead-in"
        if self.followed_by in ("code", "list", "table", "image", "callout"):
            return "a lead-in"
        return ""


def _cite_or_ref(m: re.Match) -> str:
    return " REF " if CROSSREF.match(m.group(1)) else " CITE "


def _bracket(m: re.Match) -> str:
    """A bracket that holds a citation is a citation; one of cross-references is a reference."""
    keys = [k.group(1) for k in CITE_KEY.finditer(m.group(0))]
    if not keys:
        return m.group(0)
    return " REF " if all(CROSSREF.match(k) for k in keys) else " CITE "


def citation_keys(text: str) -> list[str]:
    """The citation keys a piece of prose cites, cross-references left out."""
    text = re.sub(r"`[^`]*`", " ", text)
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"<https?://[^>]*>|https?://\S+", " ", text)
    return [m.group(1) for m in CITE_KEY.finditer(text) if not CROSSREF.match(m.group(1))]


def plain(text: str) -> str:
    """Inline markup reduced to words."""
    text = text.replace("\u2019", "'").replace("\\$", " dollars ")
    text = re.sub(r"`[^`]*`", " CODE ", text)
    text = re.sub(r"\$[^$]+\$", " MATH ", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[\^[^\]]+\]", "", text)                 # footnote markers
    text = re.sub(r"\]\([^)]*\)", "]", text)                  # link addresses
    text = re.sub(r"\]\{[^}]*\}", "]", text)                  # [text]{.class}
    text = re.sub(r"<https?://[^>]*>|https?://\S+", " URL ", text)
    text = BRACKET.sub(_bracket, text)
    text = re.sub(r"\[([^\]]*)\]", r"\1", text)               # the text of a link
    text = CITE_KEY.sub(_cite_or_ref, text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\*\*|__|(?<!\w)[*_]|[*_](?!\w)", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _kind_of_skip(line: str) -> str | None:
    """What a non-prose line is, or None when it is prose."""
    s = line.strip()
    if s.startswith("|"):
        return "table"
    if s.startswith("![") or s.startswith("[!["):
        return "image"
    if s.startswith("{{<"):
        return "shortcode"
    if LINKS_ONLY.fullmatch(s):
        return "image"
    if re.fullmatch(r"(?:-{3,}|\*{3,}|_{3,})", s):
        return "rule"
    if HTML_LINE.match(line):
        return "html"
    return None


def scan(text: str) -> tuple[list[Line], list[Paragraph]]:
    """Every prose line and heading, and the paragraphs of the prose."""
    lines = text.split("\n")
    out: list[Line] = []
    paras: list[Paragraph] = []
    current: Paragraph | None = None
    finished = False      # a blank line ended `current`; what follows is not known yet
    glue = False          # display math just ended: the paragraph goes on after it
    waiver: str | None = None
    heading = section = ""
    fence = math = comment = False
    div = details = 0
    list_mode = False
    i = 0
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                i = j + 1
                break

    def close(reason: str) -> None:
        nonlocal current, finished, glue
        if current is not None:
            current.followed_by = reason
            paras.append(current)
            current = None
        finished = glue = False

    while i < len(lines):
        raw = lines[i]
        n = i + 1
        i += 1
        s = raw.strip()
        if fence:
            if s.startswith("```") or s.startswith("~~~"):
                fence = False
            continue
        if s.startswith("```") or s.startswith("~~~"):
            close("code")
            fence = True
            list_mode = False
            continue
        if math:
            if s.endswith("$$"):
                math, glue = False, True
            continue
        if s.startswith("$$"):
            finished = False                # display math is transparent
            if len(s) > 2 and s.endswith("$$"):
                glue = True
            else:
                math = True
            continue
        if comment:
            if "-->" in s:
                comment = False
            continue
        if s.startswith("<!--"):
            m = WAIVER.search(s)
            if m:
                waiver = m.group(1).strip()
            if "-->" not in s:
                comment = True
            close("comment")
            list_mode = False
            continue
        if re.match(r"^<details\b", s, re.I):
            close("callout")
            details += 1
            continue
        if re.match(r"^</details>", s, re.I):
            close("callout")
            details = max(0, details - 1)
            continue
        if s.startswith(":::"):
            close("callout")
            list_mode = False
            if re.fullmatch(r":::+", s):
                div = max(0, div - 1)
            else:
                div += 1
            continue
        if not s:
            if current is not None and not glue:
                finished = True
            list_mode = False
            continue
        m = HEADING.match(raw)
        if m and not details:
            close("heading")
            heading = plain(m.group(2))
            if len(m.group(1)) <= 2:
                section = heading
            out.append(Line(n, raw, heading, "heading"))
            list_mode = False
            waiver = None
            continue
        skipped = _kind_of_skip(raw)
        if skipped:
            close(skipped)
            list_mode = False
            continue
        item = LIST_ITEM.match(raw)
        if s.startswith(">"):
            kind, body = "quote", s.lstrip("> ")
        elif item:
            kind, body = "list", LIST_ITEM.sub("", raw)
            list_mode = True
        elif list_mode:
            kind, body = "list", s
        else:
            kind, body = "para", s
        if details:
            kind = "details"
        elif div:
            kind = "callout"
        head = RUN_IN.match(body)
        if head:
            line = Line(n, raw, plain(body[head.end():]), kind, plain(head.group(1)))
        else:
            line = Line(n, raw, plain(body), kind)
        out.append(line)
        if current is None or finished or current.kind != kind or (kind == "list" and item):
            close("list" if item else kind)
            current = Paragraph(kind=kind, waiver=waiver, heading=heading, section=section)
            waiver = None
        glue = False
        current.lines.append(line)
    close("end")
    return out, paras


def read(path: Path) -> tuple[list[Line], list[Paragraph]]:
    return scan(path.read_text())
