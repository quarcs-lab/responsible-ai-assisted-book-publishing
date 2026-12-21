"""Assemble the submission folder, and prove it never drifts from the paper.

    .venv/bin/python scripts/submission/build_submission.py
    .venv/bin/python scripts/submission/build_submission.py --compile
    .venv/bin/python scripts/submission/build_submission.py --check
    .venv/bin/python scripts/submission/build_submission.py --allow-dirty

Packaging is a decision, not a pipeline step, so this script sits outside
`code/run_all.py` and is run deliberately.

FOUR GUARANTEES, EACH ENFORCED RATHER THAN INTENDED.

1. THE ANTI-DRIFT GUARANTEE. Every paper file in `submission/` is a
   byte-identical copy of its source in this repository, asserted by sha256 on
   every run. A copy is also nearly free in git, because git is content
   addressed and stores one blob for identical content. The corollary matters:
   if anyone ever TRANSFORMS a copy instead of copying it, the assertion fires
   AND the folder starts costing its full size in history.

2. THE ONE DELIBERATE EXCEPTION. `manuscript.tex` is DERIVED, not copied,
   because a submission system flattens an upload and the file has to compile
   beside its figures with no directory in any path. Its guarantee is therefore
   re-derivation rather than a hash: `--check` re-runs the same pure function
   and compares byte for byte, which needs no TeX Live and no data.

3. NO PLACEHOLDER SHIPS SILENTLY. Everything shipped, and every hand-authored
   source under `source/`, is scanned for [FILL, [PENDING, TODO and FIXME. What
   the scan finds is written into SUBMISSION_CHECKLIST.md as unchecked boxes.
   The prose checks in `scripts/checks/` never look at a cover letter, so
   without this scan a placeholder in one would reach an editor.

4. NO NUMBER IS TYPED BY HAND, EVEN IN A COVER LETTER. Files under `source/`
   use {{macroName}} placeholders, filled here from `tables/estimates.tex`.

WHY THE CLEAN-TREE PRECONDITION RECORDS THE LAST-TOUCHING COMMIT AND NOT HEAD.
A folder that recorded HEAD would change every time it was committed, so
`git status` could never be clean after a rebuild, and a dirty tree is exactly
what this precondition exists to detect.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import os
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code"))
import config as C          # noqa: E402

DEST = ROOT / "submission"
MARKERS = ("[FILL", "[PENDING", "TODO", "FIXME")
# Never pruned: `source/` holds the hand-authored originals, and `submitted/`
# holds whatever the submission system built, which nothing here can regenerate.
PRUNE_NEVER = ("source", "submitted")
# Pinned so pdftex stamps are fixed and a rebuild stays byte-stable, which is
# what keeps `git status` clean after running this script.
SOURCE_DATE_EPOCH = "1767225600"

TEX_ARTIFACTS = ("cover_letter", "highlights", "title_page")


def replication_code() -> list[str]:
    """The code files the replication runner stages, read from the runner itself.

    One list, in scripts/replication/run_replication.py, so the package can
    never ship a module the runner does not use, or miss one it does.
    """
    path = ROOT / "scripts" / "replication" / "run_replication.py"
    spec = importlib.util.spec_from_file_location("run_replication", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return list(module.CODE_FILES)


REPLICATION_CODE = replication_code()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------- #
# the plan
# --------------------------------------------------------------------------- #
class Plan:
    """A list of (destination, bytes, provenance) records.

    Nothing is written until the whole plan exists and every precondition has
    passed, so a build that is going to fail fails before it has half-written
    the folder.
    """

    def __init__(self, require_sources: bool = True):
        self.records: list[tuple[pathlib.Path, bytes, str]] = []
        self.copies: list[tuple[pathlib.Path, pathlib.Path]] = []
        self.require_sources = require_sources

    def copy(self, src: pathlib.Path, rel: str) -> None:
        if not src.exists():
            if self.require_sources:
                raise SystemExit(f"submission: missing source {src}")
            return
        self.records.append((DEST / rel, src.read_bytes(),
                             f"copy of {src.relative_to(ROOT) if ROOT in src.parents else src}"))
        self.copies.append((src, DEST / rel))

    def text(self, rel: str, body: str, provenance: str) -> None:
        self.records.append((DEST / rel, body.encode(), provenance))


# --------------------------------------------------------------------------- #
# the one derived file
# --------------------------------------------------------------------------- #
def macro_values() -> dict[str, str]:
    out = {}
    path = C.TABLES / C.ESTIMATES_TEX
    if not path.exists():
        return out
    for line in path.read_text().splitlines():
        m = re.match(r"^\\newcommand\{\\([A-Za-z]+)\}\{(.*)\}\s*$", line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def flatten_manuscript(source: str, tables: dict[str, str],
                       bbl: str | None) -> str:
    """Inline everything a flattened upload cannot resolve. A PURE function.

    `--check` re-runs this on the same inputs and compares the result with the
    shipped file byte for byte, which is what makes the derived file auditable
    without a LaTeX installation.
    """
    out: list[str] = []
    for line in source.splitlines():
        stripped = line.strip()

        # A submission system flattens the upload, so no path may survive.
        if stripped.startswith("\\graphicspath") or "\\input@path" in stripped:
            continue

        # An \input{} is not always alone on its line: the exhibits are wrapped
        # as \widetable{\input{tab2_levels.tex}}. Splitting the line around the
        # token keeps the wrapper intact. The two fragments are emitted only
        # when they are non-empty, because \widetable is not \long and a blank
        # line inside its argument would end the paragraph and break the build.
        m = re.search(r"\\input\{([^}]+)\}", line)
        if m:
            name = m.group(1)
            key = name if name.endswith(".tex") else name + ".tex"
            pre, post = line[:m.start()], line[m.end():]
            if name in ("estimates.tex", "estimates"):
                continue          # nothing expands from it after inlining
            if key in tables:
                if pre.strip():
                    out.append(pre)
                out.append(f"% inlined from tables/{key}")
                out.extend(tables[key].rstrip("\n").splitlines())
                if post.strip():
                    out.append(post)
                continue

        if stripped.startswith("\\bibliography{"):
            if bbl is not None:
                out.append("% inlined bibliography (resolved .bbl)")
                out.extend(bbl.rstrip("\n").splitlines())
            continue

        # Figures must be referenced by a bare filename.
        line = re.sub(r"(\\includegraphics(?:\[[^\]]*\])?\{)[^}]*/([^}]+\})",
                      r"\1\2", line)
        out.append(line)
    return "\n".join(out) + "\n"


def extract_bbl(shipped: str) -> str | None:
    """Lift the inlined bibliography back out of a shipped flat manuscript."""
    lines = shipped.splitlines()
    try:
        start = lines.index("% inlined bibliography (resolved .bbl)")
    except ValueError:
        return None
    body = []
    for line in lines[start + 1:]:
        body.append(line)
        if line.strip() == r"\end{thebibliography}":
            break
    return "\n".join(body) + "\n"


COMMENT = re.compile(r"(?<!\\)%")


def render_source(body: str, macros: dict[str, str]) -> str:
    """Fill {{macroName}} placeholders from tables/estimates.tex.

    Substitution stops at an unescaped `%`, so the comment that DOCUMENTS the
    notation is not parsed as an instance of it. That is not hypothetical: the
    header of each file under source/ explains {{macroName}} to whoever edits
    it next, and without this the build refused to run.
    """
    def repl(m):
        name = m.group(1)
        if name not in macros:
            raise SystemExit(
                f"submission: {{{{{name}}}}} is not defined in "
                f"tables/{C.ESTIMATES_TEX}. A cover letter may not carry a "
                "number the pipeline does not produce.")
        return macros[name]

    out = []
    for line in body.splitlines():
        m = COMMENT.search(line)
        code, comment = (line[:m.start()], line[m.start():]) if m else (line, "")
        out.append(re.sub(r"\{\{([A-Za-z]+)\}\}", repl, code) + comment)
    return "\n".join(out) + ("\n" if body.endswith("\n") else "")


# --------------------------------------------------------------------------- #
# preconditions
# --------------------------------------------------------------------------- #
def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args],
                          capture_output=True, text=True).stdout.strip()


def precondition_clean_tree(allow_dirty: bool) -> str:
    watched = ["manuscript.tex", "appendix.tex", "references.bib",
               "tables", "figures", "data/clean", "code", "scripts"]
    dirty = git("status", "--porcelain", "--", *watched)
    if dirty and not allow_dirty:
        raise SystemExit(
            "submission: the working tree is dirty in the files this folder "
            "ships:\n" + dirty +
            "\nCommit or stash first, or pass --allow-dirty and accept that "
            "the recorded provenance will name a commit that does not contain "
            "what was shipped.")
    # The commit that last CHANGED the shipped sources, not HEAD.
    return git("log", "-1", "--format=%H", "--", *watched) or "not a git repository"


def strip_comments_and_verb(text: str) -> str:
    """Remove what LaTeX will never execute, before searching for machinery.

    A header comment that DOCUMENTS the \\input{} convention, and a sentence
    that shows \\input{} to the reader inside \\verb, are both prose. Searching
    the raw text for them reports the paper describing itself as a path that
    survived flattening, which is a false alarm that trains people to ignore
    the gate.
    """
    out = []
    for line in text.splitlines():
        line = re.sub(r"\\verb\|[^|]*\|", "VERB", line)
        m = COMMENT.search(line)
        out.append(line[:m.start()] if m else line)
    return "\n".join(out)


def precondition_flat(raw: str) -> None:
    flat = strip_comments_and_verb(raw)
    for bad, why in (
        (r"\\input\{", "an \\input{} survived; a flattened upload cannot resolve it"),
        (r"\\graphicspath", "a \\graphicspath survived"),
        (r"\\input@path", "an \\input@path survived"),
        (r"\\bibliography\{", "a \\bibliography{} survived; the .bbl was not inlined"),
    ):
        if re.search(bad, flat):
            raise SystemExit(f"submission: {why}")
    for m in re.finditer(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", flat):
        if "/" in m.group(1):
            raise SystemExit(
                f"submission: \\includegraphics names a directory: {m.group(1)}")

    # The flattened file drops \input{estimates.tex}, because a flat upload
    # cannot resolve a path. Any macro still standing in the prose therefore
    # becomes an undefined control sequence at the production desk, and the
    # first sign of it is a failed compile in an email from a typesetter.
    # Catch it here instead, and name the fix.
    defined = set(macro_values())
    survivors = sorted({m.group(1) for m in re.finditer(r"\\([A-Za-z]+)", flat)}
                       & defined)
    if survivors:
        raise SystemExit(
            f"submission: {len(survivors)} estimate macro(s) survive in the "
            f"prose, starting with \\{survivors[0]}. The flattened manuscript "
            "carries no macro definitions, so these would be undefined at the "
            "production desk. Run:\n"
            "  python code/tools/inline_estimates.py")


def precondition_journal(flat: str) -> list[str]:
    """Report the configured journal gates. Every ceiling ships as None."""
    notes = []
    for key, label in (("body_words", "body word count"),
                       ("abstract_words", "abstract word count"),
                       ("keywords_max", "keyword count"),
                       ("jel_max", "JEL code count"),
                       ("exhibits_max", "exhibit count")):
        if C.JOURNAL.get(key) is None:
            notes.append(f"SKIP  {label}: no ceiling configured "
                         "(set it in config.JOURNAL when you choose a journal)")
    kw = re.search(r"\\begin\{keyword\}(.*?)\\end\{keyword\}", flat, re.S)
    if kw:
        body = kw.group(1)
        jel = body.split("\\JEL")[1] if "\\JEL" in body else ""
        n_kw = len([x for x in body.split("\\JEL")[0].split("\\sep") if x.strip()])
        n_jel = len([x for x in jel.split("\\sep") if x.strip()])
        notes.append(f"INFO  {n_kw} keyword(s), {n_jel} JEL code(s)")
    n_tab = len(re.findall(r"\\begin\{table\}", flat))
    n_fig = len(re.findall(r"\\begin\{figure\}", flat))
    notes.append(f"INFO  {n_tab} table(s) and {n_fig} figure(s) in the article")
    return notes


def scan_markers(plan: Plan) -> list[tuple[str, int, str]]:
    """Every placeholder in anything shipped, plus the hand-authored sources.

    Two kinds of noise are suppressed, because a checklist that lists things
    nobody has to do is a checklist people learn to skim.

    A line carrying `MARKER-DOC` is a line that DOCUMENTS the notation rather
    than using it, such as the header comment explaining what [FILL means to
    whoever edits the file next. Without the opt-out, the documentation counts
    itself as a blocker.

    A rendered artifact is skipped when its `source/` original is also scanned,
    because the rendered copy inherits every marker from it and listing both
    doubles the checklist without adding information.
    """
    rendered_from_source = {f"{stem}.tex" for stem in TEX_ARTIFACTS}
    targets = [(str(p.relative_to(DEST)), body)
               for p, body, _ in plan.records
               if p.suffix in {".tex", ".md", ".bib", ".txt"}
               and p.name not in rendered_from_source]
    if (DEST / "source").exists():
        for p in sorted((DEST / "source").glob("*")):
            if p.is_file():
                targets.append((f"source/{p.name}", p.read_bytes()))

    found = []
    for name, body in targets:
        try:
            text = body.decode()
        except UnicodeDecodeError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if "MARKER-DOC" in line:
                continue
            if any(marker in line for marker in MARKERS):
                found.append((name, i, line.strip()[:110]))
    return found


# --------------------------------------------------------------------------- #
# build the plan
# --------------------------------------------------------------------------- #
def build_plan(require_sources: bool = True,
               bbl_override: str | None = None) -> tuple[Plan, str]:
    plan = Plan(require_sources=require_sources)
    macros = macro_values()

    tables = {p.name: p.read_text() for p in sorted(C.TABLES.glob("*.tex"))}
    bbl = bbl_override
    if bbl is None:
        bbl_path = ROOT / "manuscript.bbl"
        bbl = bbl_path.read_text() if bbl_path.exists() else None

    flat = flatten_manuscript((ROOT / "manuscript.tex").read_text(), tables, bbl)
    plan.text("manuscript.tex", flat,
              "derived from manuscript.tex by flatten_manuscript(); "
              "re-derived and compared byte for byte under --check")

    plan.copy(ROOT / "appendix.tex", "appendix.tex")
    plan.copy(ROOT / "references.bib", "references.bib")

    for p in sorted(C.TABLES.glob("*.tex")):
        plan.copy(p, f"tables/{p.name}")
    for p in sorted(C.FIGURES.glob("*.pdf")):
        plan.copy(p, f"figures/{p.name}")
        # A second copy beside manuscript.tex, because the flattened file names
        # figures by bare filename. Identical bytes, so git stores one blob.
        plan.copy(p, p.name)

    for name in ("elsarticle.cls", "elsarticle-harv.bst"):
        try:
            located = subprocess.run(["kpsewhich", name], capture_output=True,
                                     text=True).stdout.strip()
        except FileNotFoundError:
            # No TeX Live on this machine, as in the CI check job. The class
            # files are copies of TeX Live files rather than of repository
            # sources, so --check has nothing to compare them against and skips
            # them, as its docstring promises. A build cannot skip them.
            # Ported from project2026d (commit 7afb4c6), issue #19.
            if require_sources:
                raise SystemExit(f"submission: kpsewhich not found, so {name} "
                                 "cannot be copied; a build needs TeX Live.")
            located = ""
        if located:
            plan.copy(pathlib.Path(located), name)

    for stem in TEX_ARTIFACTS:
        src = DEST / "source" / f"{stem}.tex"
        if src.exists():
            plan.text(f"{stem}.tex", render_source(src.read_text(), macros),
                      f"source/{stem}.tex, placeholders resolved from "
                      f"tables/{C.ESTIMATES_TEX}")

    plan.copy(ROOT / "scripts" / "replication" / "run_replication.py",
              "replication/run_replication.py")
    for name in REPLICATION_CODE:
        plan.copy(ROOT / "code" / name, f"replication/code/{name}")
    for p in sorted((ROOT / "data" / "clean").glob("*")):
        if p.is_file():
            plan.copy(p, f"replication/data/clean/{p.name}")
    return plan, flat


# --------------------------------------------------------------------------- #
# write
# --------------------------------------------------------------------------- #
def prune_stale(plan: Plan) -> list[str]:
    """Delete anything the folder no longer produces.

    Without this, consolidating two figures into one leaves both originals in
    the folder, and the submission ships a figure the paper does not reference.
    """
    wanted = {p.resolve() for p, _, _ in plan.records}
    removed = []
    for p in sorted(DEST.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(DEST)
        if rel.parts and rel.parts[0] in PRUNE_NEVER:
            continue
        if rel.name in {"MANIFEST.sha256", "SUBMISSION_CHECKLIST.md", "README.md"}:
            continue
        if p.suffix in {".pdf"} and rel.parent == pathlib.Path("."):
            if p.resolve() not in wanted:
                removed.append(str(rel))
                p.unlink()
            continue
        if p.resolve() not in wanted:
            removed.append(str(rel))
            p.unlink()
    return removed


def write_if_changed(path: pathlib.Path, body: bytes) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() == body:
        return False
    path.write_bytes(body)
    return True


def compile_pdfs() -> None:
    env = dict(os.environ, SOURCE_DATE_EPOCH=SOURCE_DATE_EPOCH)
    for stem in ("manuscript", "appendix", *TEX_ARTIFACTS):
        tex = DEST / f"{stem}.tex"
        if not tex.exists():
            continue
        r = subprocess.run(
            ["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error",
             f"{stem}.tex"], cwd=str(DEST), env=env,
            capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"submission: {stem}.tex failed to compile")
        log = (DEST / f"{stem}.log")
        if log.exists() and "There were undefined references" in log.read_text():
            # latexmk returns 0 on an undefined reference, so the log is the
            # only place this shows up.
            print(f"  WARNING {stem}.tex has undefined references")


# --------------------------------------------------------------------------- #
def do_check() -> int:
    """Read-only verification. No TeX Live and no derived data required."""
    if not (DEST / "manuscript.tex").exists():
        print("submission --check: submission/manuscript.tex does not exist. "
              "Run the builder first:\n"
              "  python scripts/submission/build_submission.py")
        return 1

    shipped = (DEST / "manuscript.tex").read_text()
    plan, flat = build_plan(require_sources=False,
                            bbl_override=extract_bbl(shipped))

    problems = []
    if flat != shipped:
        problems.append(
            "submission/manuscript.tex does not re-derive from manuscript.tex. "
            "Either it was hand-edited, or the folder was not rebuilt after the "
            "paper changed.")

    matched = 0
    for src, dst in plan.copies:
        if not dst.exists():
            problems.append(f"missing from the folder: {dst.relative_to(DEST)}")
        elif sha(src.read_bytes()) != sha(dst.read_bytes()):
            problems.append(f"drifted from its source: {dst.relative_to(DEST)}")
        else:
            matched += 1

    markers = scan_markers(plan)
    print(f"submission --check: {matched} file(s) match their repository source "
          "by sha256, and manuscript.tex re-derives byte for byte."
          if not problems else "submission --check: FAILED")
    for p in problems:
        print("  " + p)
    for note in precondition_journal(shipped):
        print("  " + note)
    if markers:
        print(f"  {len(markers)} placeholder(s) still to clear "
              "(see SUBMISSION_CHECKLIST.md)")
    return 1 if problems else 0


def do_build(args) -> int:
    head = precondition_clean_tree(args.allow_dirty)
    plan, flat = build_plan(require_sources=True)
    precondition_flat(flat)

    DEST.mkdir(parents=True, exist_ok=True)
    removed = prune_stale(plan)
    written = sum(write_if_changed(p, body) for p, body, _ in plan.records)

    if args.compile:
        compile_pdfs()

    # The anti-drift assertion, run against what is actually on disk.
    for src, dst in plan.copies:
        assert sha(src.read_bytes()) == sha(dst.read_bytes()), (
            f"{dst.relative_to(DEST)} is not byte-identical to {src}. "
            "Something transformed a copy instead of copying it.")

    markers = scan_markers(plan)
    notes = precondition_journal(flat)

    manifest = [f"# Source commit: {head}",
                "# Every entry below is asserted on every build.", ""]
    for p, body, provenance in sorted(plan.records, key=lambda r: str(r[0])):
        manifest.append(f"{sha(body)}  {p.relative_to(DEST)}  # {provenance}")
    write_if_changed(DEST / "MANIFEST.sha256",
                     ("\n".join(manifest) + "\n").encode())

    checklist = [
        "# Submission checklist", "",
        "This file is generated by `scripts/submission/build_submission.py`.",
        "Do not edit it; clear the blockers and rebuild.", "",
        "## Machine-checked gates", "",
        f"- every shipped paper file is byte-identical to its repository source "
        f"({len(plan.copies)} files)",
        "- `manuscript.tex` re-derives from the repository source byte for byte",
        "- no file path survives in the flattened manuscript", "",
    ]
    checklist += [f"- {n}" for n in notes]
    checklist += ["", "## Blockers a human must clear before submitting", ""]
    if markers:
        checklist += [f"- [ ] `{f}` line {i}: `{t}`" for f, i, t in markers]
    else:
        checklist.append("- none found")
    write_if_changed(DEST / "SUBMISSION_CHECKLIST.md",
                     ("\n".join(checklist) + "\n").encode())

    print(f"submission: {len(plan.records)} file(s) planned, {written} written, "
          f"{len(removed)} pruned")
    for note in notes:
        print("  " + note)
    print(f"  {len(markers)} placeholder(s) still to clear "
          f"(see submission/SUBMISSION_CHECKLIST.md)")
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="read-only verification; writes nothing")
    ap.add_argument("--compile", action="store_true",
                    help="also build the PDFs inside the folder")
    ap.add_argument("--allow-dirty", action="store_true",
                    help="build from a dirty working tree")
    args = ap.parse_args()
    sys.exit(do_check() if args.check else do_build(args))


if __name__ == "__main__":
    main()
