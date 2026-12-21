r"""Classify a pull request as low or high risk, and hold a high one until the
owner has read it at a desk (issue #6, decision D-0019).

    python3 scripts/checks/risk_gate.py classify [--base origin/main] [--head HEAD]
        Preview, from local git: which class would this branch get, and why.

    python3 scripts/checks/risk_gate.py gate --repo OWNER/NAME --pr N
        The CI check. Reads the pull request through the GitHub API only and
        exits 1 when the class is high and no valid `desk-reviewed` label is on
        it. Needs GH_TOKEN; reads HEAD_SHA and DESK_REVIEWERS from the
        environment and writes its verdict to GITHUB_STEP_SUMMARY if set.

THE CLASSES. Low means a change a reader can judge on a phone: Markdown
documentation under docs/, LOG.md, DECISIONS.md and README.md. Everything else is high: code, data,
chapter sources, generated notebooks, companions, the site and hub skeletons,
the book configuration, scripts, workflows, agent settings and hooks,
CLAUDE.md, dependency files, the bibliography, and any path this list does not
name. Unknown means high, because a new kind of file should be read before it
is trusted.

ONE EXCEPTION: A PROSE-ONLY CHAPTER EDIT IS LOW (issue #13). The gate reads
both versions of the file, never the diff alone, because a hunk cannot tell
which side of a code fence a line is on. A changed `src/<slug>.qmd` is low when
its front matter and every fenced block are unchanged and every changed line
is plain prose on an allowlist (prose_problem below): no digit, so a phone
never has to check a number, and nothing that runs, embeds, links, styles or
defines something. A changed `notebooks/<slug>.ipynb` is low when its chapter
source changed in the same pull request, its cells pair up one to one and
differ only in the text of markdown cells, and its metadata differs at most in
the source hash of its freshness record; stage 03 writes exactly that when
only prose changed. The notebook gate, a required check,
proves that the markdown of the notebook is what the source builds to (rule
F). A file that cannot be read in both versions, a new or removed chapter
among them, is high.

THE LABEL. A high pull request passes only when all of these hold:
  1. the `desk-reviewed` label is on it now;
  2. the last person to add that label is listed in DESK_REVIEWERS (a repository
     variable), so a bot or an agent token cannot release it;
  3. the label was given to the current head and nothing moved since. The
     check reads this workflow's own runs, whose commit GitHub records
     (head_sha) and no workflow can change: the run the label started, and
     every later run, must show the current head, the last push before the
     label must too, and no push or base change may follow the label. A push
     back to an older commit still counts as a push.
If DESK_REVIEWERS is empty, or a fact cannot be read, the check fails closed.

THE HONEST LIMIT. With a single owner the label is a deliberate speed bump and
not a lock: an agent working with the owner's own credentials could add it.
The guard refuses that from a shell, and rule 2 refuses it from any bot.
A second limit: on GitHub Team a pull request that edits a workflow can add a
check with any name, this one included, and only Enterprise Cloud can require a
workflow that a pull request cannot edit. Such a pull request is always high,
and the reasons say so when the edit names this check.

Standard library only, so the runner's own python3 runs it with nothing
installed. The workflow runs the copy of this file on the base branch, never
the copy in the pull request, so a pull request cannot rewrite its own gate.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import unicodedata
from datetime import datetime
from urllib.parse import quote

# The shared chapter reader, standard library only, from the same base checkout.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qmd  # noqa: E402

LABEL = "desk-reviewed"
LOW_FILES = {"LOG.md", "DECISIONS.md", "README.md"}
LOW_PREFIXES = ("docs/",)
HIGH_REASONS = [
    ("code/", "pipeline code"),
    ("data/", "data"),
    ("src/", "chapter sources"),
    ("notebooks/", "generated notebooks"),
    ("companions/", "companions (quizzes, slides, apps, media)"),
    ("site/", "the site skeleton"),
    ("hub/", "the hub skeleton"),
    ("book.yml", "the book configuration"),
    ("scripts/", "scripts and checks"),
    (".github/", "workflows and repository settings"),
    (".claude/", "agent settings, hooks and skills"),
    (".githooks/", "git hooks"),
    (".template/", "the template manifest"),
]


# --------------------------------------------------------------------------- #
# The rules: pure functions, tested in scripts/tests/test_risk_gate.py
# --------------------------------------------------------------------------- #
def changed_lines(patch: str | None) -> list[str] | None:
    """Added and removed lines of a unified diff, or None if there is no patch
    text (GitHub omits it for binary files and very large diffs)."""
    if patch is None:
        return None
    out, in_hunk = [], False
    for line in patch.splitlines():
        if line.startswith("@@"):
            in_hunk = True
            continue
        if in_hunk and line[:1] in ("+", "-"):
            out.append(line[1:])
    return out


def classify_file(path: str, lines: list[str] | None) -> str | None:
    """None for a low-risk change, else the reason it is high risk."""
    for prefix, why in HIGH_REASONS:
        if path.startswith(prefix):
            if path.startswith(".github/workflows/") and lines \
                    and any("risk-gate" in line for line in lines):
                why += ("; it names the risk-gate check, so a check of that name on "
                        "this pull request may come from this pull request")
            return why
    # Only Markdown under docs/ is low: a .qmd, a script or a stylesheet there
    # could be included in a page, so it is read at a desk like any other file.
    if path in LOW_FILES or (path.startswith(LOW_PREFIXES) and path.endswith(".md")):
        return None
    return "not on the low-risk list"


CHAPTER = re.compile(r"src/([a-z0-9][a-z0-9-]*)\.qmd")
NOTEBOOK = re.compile(r"notebooks/([a-z0-9][a-z0-9-]*)\.ipynb")
# Two readings of a code fence. CommonMark allows at most three spaces before
# a fence; a looser reader takes any indentation. The frame is taken under
# both, so a line that either reading puts inside a fence is never prose.
FENCE_STRICT = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
FENCE_LOOSE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")

# A low chapter line is checked against an ALLOWLIST, never a list of known
# dangers: whatever this does not name is high, so markup nobody thought of is
# read at a desk. Outside math a changed line may hold letters, spaces, plain
# punctuation, emphasis, a heading or list marker, a Quarto cross-reference
# and a Pandoc citation. Inside $...$ it may hold letters, operators, braces
# and the TeX commands below, none of which can link, load, style or define
# anything. Citation keys are found with the reader the references gate uses
# (qmd.citation_keys), so a key that is not in the bibliography fails that
# gate, which every pull request must pass.
PROSE_MARKS = set(" \t.,;:!?'\"()*_-/@‘’“”«»¿¡–—…")
MATH_MARKS = set(" \t+-=*/^_(),.'|!:;[]{}")
MATH_COMMANDS = set("""
    alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi
    varpi rho varrho sigma varsigma tau upsilon phi varphi chi psi omega Gamma Delta Theta Lambda Xi
    Pi Sigma Upsilon Phi Psi Omega
    cdot times div pm mp ast star circ bullet frac dfrac tfrac sqrt left right big Big bigg Bigg
    bar hat tilde dot ddot vec overline underline widehat widetilde prime
    ln log exp max min sup inf lim arg sum prod int partial nabla infty
    approx sim simeq equiv propto le leq ge geq lt gt ne neq ll gg
    to gets rightarrow leftarrow Rightarrow Leftarrow leftrightarrow Leftrightarrow iff implies
    uparrow downarrow quad qquad ldots cdots dots vdots
    text textrm textit textbf mathrm mathit mathbf mathcal mathbb operatorname
    in notin forall exists cup cap subset subseteq setminus emptyset varnothing mid vert Vert
    langle rangle lbrace rbrace colon perp parallel neg land lor wedge vee top dagger
""".split()) | set(",;:! {}|")
HEADING = re.compile(r"^#{1,6}\s")
LIST_ITEM = re.compile(r"^\s*[-*+]\s")
# A citation key is replaced by a character no source may hold, so a bracket
# that merely contains the word CITE is never taken for a citation, and a
# bracket followed by a link target or a colon (a reference definition) stays.
CITED = "\x00"
CITE_BRACKET = re.compile(r"\[[^\[\]]*\x00[^\[\]]*\](?!\s*[(\[{:])")


def qmd_frame(text: str, strict: bool = True) -> list[str]:
    """What a chapter source holds besides prose, in order: every fenced block,
    and every block Pandoc could read as YAML metadata, the front matter among
    them. Under `strict`, fences follow CommonMark (at most three spaces of
    indent; closed only by the same character, at least as long); otherwise any
    indentation opens or closes one. A YAML block opens on a `---` line followed
    by a line that is not blank and runs to the next `---` or `...` line; under
    `strict` only an unindented line delimits it, as in Pandoc, otherwise an
    indented one does too."""
    fence = FENCE_STRICT if strict else FENCE_LOOSE

    def delimiter(line: str, marks: str) -> bool:
        # Pandoc: an unindented --- (or ... to close), trailing spaces allowed;
        # the loose reading also takes an indented one.
        body = line.rstrip(" \t") if strict else line.strip()
        return body in {m * 3 for m in marks}

    lines = text.split("\n")
    frame: list[str] = []
    i = 0
    while i < len(lines):
        line, m = lines[i], fence.match(lines[i])
        if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            opener, j = m.group(1), i + 1
            while j < len(lines):
                c = fence.match(lines[j])
                if c and c.group(1)[0] == opener[0] and len(c.group(1)) >= len(opener) and not c.group(2).strip():
                    break
                j += 1
        elif delimiter(line, "-") and (i == 0 or (i + 1 < len(lines) and lines[i + 1].strip())):
            j = next((k for k in range(i + 1, len(lines)) if delimiter(lines[k], "-.")), len(lines) - 1)
        else:
            i += 1
            continue
        frame.append("\n".join(lines[i:j + 1]))
        i = j + 1
    return frame


def strip_citations(line: str) -> str:
    """The line with every citation key the references gate reads replaced by CITED.
    A cross-reference such as @fig-growth stays, digits and all."""
    return qmd.CITE_KEY.sub(lambda m: m.group(0) if qmd.CROSSREF.match(m.group(1)) else CITED, line)


def prose_problem(line: str) -> str | None:
    """None when a changed line is plain prose a phone can check, else what it holds."""
    if not line.strip():
        return None
    if any(unicodedata.category(c) in ("Cc", "Cf") and c != "\t" for c in line):
        return "a control or formatting character"
    text = strip_citations(line)
    if re.search(r"\d", text):
        return "a digit"
    if not re.search(r"[^\W\d_]", line):
        return "a line with no letters, such as a block marker"
    parts = text.replace("$$", "$").split("$")
    if len(parts) % 2 == 0:
        return "math that does not close on the line"
    for i, part in enumerate(parts):
        if i % 2:
            for cmd in re.finditer(r"\\([A-Za-z]+|.?)", part):
                if cmd.group(1) not in MATH_COMMANDS:
                    return f"the TeX command \\{cmd.group(1)}"
            bad = {c for c in re.sub(r"\\([A-Za-z]+|.?)", " ", part) if not (c.isalpha() or c in MATH_MARKS)}
        else:
            if i == 0:
                part = LIST_ITEM.sub(" ", HEADING.sub(" ", part))
            # Only the brackets and the keys go: Pandoc renders the prefix and suffix of a
            # citation as inline Markdown, so they face the same checks as the prose around them.
            part = CITE_BRACKET.sub(lambda m: " " + m.group(0)[1:-1] + " ", part).replace(CITED, " ")
            if re.search(r":\S|//", part):
                return "a web address or a link scheme"
            bad = {c for c in part if not (c.isalpha() or c in PROSE_MARKS)}
        if bad:
            return "markup or a character outside plain prose (" + " ".join(sorted(repr(c) for c in bad)) + ")"
    return None


def chapter_edit(base: str, head: str, lines: list[str] | None) -> str | None:
    """None when a chapter source changed prose alone, else why it is high."""
    if lines is None:
        return "chapter sources; no patch text to read"
    if qmd_frame(base) != qmd_frame(head) or qmd_frame(base, False) != qmd_frame(head, False):
        return "chapter sources; a code cell, a metadata block or the front matter changed"
    for line in lines:
        problem = prose_problem(line)
        if problem == "a digit":
            return "chapter sources; a changed line holds a digit"
        if problem:
            return f"chapter sources; a changed line holds markup a phone cannot check: {problem}"
    return None


def notebook_edit(base: str, head: str) -> str | None:
    """None when a notebook changed in the text of its markdown cells and its source hash alone.

    A prose-only edit cannot add or remove a cell (that takes a code fence or a
    `<!-- cell -->` line, which chapter_edit refuses), so the cells must pair
    up one to one, and in each pair everything but the text of a markdown cell
    must be identical: kind, id, metadata, attachments, code and outputs."""
    try:
        old, new = json.loads(base), json.loads(head)
        old_cells, new_cells = old["cells"], new["cells"]
        pairs = list(zip(old_cells, new_cells, strict=True))
    except (ValueError, KeyError, TypeError):
        return "generated notebooks; a version does not parse, or a cell was added or removed"

    def frame(cell):
        if not isinstance(cell, dict):
            return cell
        return {k: v for k, v in cell.items() if not (k == "source" and cell.get("cell_type") == "markdown")}

    def settings(nb):
        meta = json.loads(json.dumps(nb.get("metadata", {})))
        meta.get("book", {}).get("freshness", {}).pop("source", None)
        return meta, nb.get("nbformat"), nb.get("nbformat_minor"), sorted(nb)

    if any(frame(a) != frame(b) for a, b in pairs):
        return "generated notebooks; a code cell, an output or a cell setting changed"
    if settings(old) != settings(new):
        return "generated notebooks; its metadata changed beyond the source hash"
    return None


def prose_only(path: str, lines: list[str] | None, paths: set[str], read) -> str | None:
    """None when a chapter source or its notebook changed prose alone, else why it is high."""
    chapter = CHAPTER.fullmatch(path)
    notebook = NOTEBOOK.fullmatch(path)
    if notebook and f"src/{notebook.group(1)}.qmd" not in paths:
        return "generated notebooks; changed without its chapter source"
    try:
        base, head = read(path)
    except Exception as exc:  # noqa: BLE001 - any failure to read means high
        return f"{'chapter sources' if chapter else 'generated notebooks'}; both versions could not be " \
               f"read, as for a new or removed chapter ({str(exc)[:120]})"
    return chapter_edit(base, head, lines) if chapter else notebook_edit(base, head)


GATE_PATH = ".github/workflows/risk-gate.yml"
PUSH_ACTIONS = ("opened", "synchronize", "reopened")


RUN_TITLE = re.compile(r"risk-gate #(\d+) ([a-z_]+)")


def label_freshness(label_at: str, gate_runs: list[dict], base_changes: list[str],
                    pr: int, head: dict) -> tuple[bool, str]:
    """Whether the label was given to the current head, and nothing moved since.

    `gate_runs` are runs of this workflow, each {"event", "path", "title", "at",
    "sha", "ref", "repo"}; `head` is {"sha", "ref", "repo"} of the pull request.
    The commit of a run is read from fields GitHub sets and no workflow can
    change: head_sha, head_branch and head_repository, which for
    pull_request_target name the head of the pull request. A run counts only
    if its event is pull_request_target, its path is this workflow and its
    head ref is this pull request's; its title, the run-name "risk-gate #<pr>
    <action>", supplies the number and the action. A forged run can therefore
    add a record, but every record states a true head, and an extra record
    can only fail the check. Five conditions:
      1. at least one run at or after the label (the run the label started)
         recorded the head at that moment;
      2. every run at or after the label recorded the current head;
      3. no push run (opened, synchronize, reopened) at or after the label;
      4. the latest push run before the label recorded the current head, with
         no tie;
      5. no change of base branch at or after the label.
    A title of this pull request that does not parse fails closed.
    """
    label_t = parse_time(label_at)
    mine = []
    for r in gate_runs:
        if (r.get("event") != "pull_request_target" or r.get("path") != GATE_PATH
                or r.get("ref") != head["ref"] or r.get("repo") != head["repo"]
                or not head["ref"] or not head["repo"]):
            continue
        title = r.get("title") or ""
        m = RUN_TITLE.fullmatch(title)
        if not m:
            if title.startswith(f"risk-gate #{pr} "):
                return False, f"A run title of this workflow does not parse: {title!r}."
            continue
        if int(m.group(1)) == pr:
            mine.append((parse_time(r["at"]), m.group(2), r.get("sha")))
    stale = (f"Commits or a base change arrived after the `{LABEL}` label was added. "
             f"Read them, then remove the label and add it again.")
    after = [x for x in mine if x[0] >= label_t]
    if any(parse_time(b) >= label_t for b in base_changes):
        return False, stale
    if any(action in PUSH_ACTIONS or sha != head["sha"] for _, action, sha in after):
        return False, stale
    if not after:
        return False, ("No run of this workflow recorded the head when the label was "
                       "added. Remove the label and add it again.")
    pushes = sorted((t, sha) for t, action, sha in mine if t < label_t and action in PUSH_ACTIONS)
    latest = {sha for t, sha in pushes if pushes and t == pushes[-1][0]}
    if latest != {head["sha"]}:
        return False, ("The last recorded push before the label is not the current head, "
                       "so the label cannot be tied to this commit. Close and reopen the "
                       "pull request (that records the head), then add the label again.")
    return True, "the label was given to the current head, and nothing moved since"


def classify(changes: list[tuple[str, list[str] | None]], read=None) -> tuple[str, list[str]]:
    """('low' | 'high', reasons). `changes` holds (path, changed lines);
    `read(path)` returns the (base, head) texts of a file, or raises. Without
    `read`, a chapter edit is always high."""
    reasons = []
    paths = {path for path, _ in changes}
    for path, lines in changes:
        why = classify_file(path, lines)
        if why and read is not None and (CHAPTER.fullmatch(path) or NOTEBOOK.fullmatch(path)):
            why = prose_only(path, lines, paths, read)
        if why:
            reasons.append(f"`{path}`: {why}")
    return ("high" if reasons else "low"), reasons


def parse_time(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def reviewers_from(raw: str | None) -> set[str]:
    return {r.strip().lstrip("@").lower() for r in re.split(r"[,\s]+", raw or "") if r.strip()}


def label_verdict(labels_now: list[str], label_events: list[dict], reviewers: set[str],
                  changed_since) -> tuple[bool, str]:
    """Whether a high-risk pull request may pass, and why.

    `label_events` are the `labeled` events for LABEL, each {"actor", "at"};
    `changed_since(label_at)` returns (fresh, why) from label_freshness, or None
    when the run history cannot be read.
    """
    if LABEL not in labels_now:
        return False, (f"High risk: read it at a desk (the diff and the PDF artifact), "
                       f"then add the `{LABEL}` label.")
    if not reviewers:
        return False, ("The repository variable DESK_REVIEWERS is empty, so no label "
                       "can count. Set it to the owner's GitHub login (issue #16).")
    if not label_events:
        return False, f"The `{LABEL}` label is on, but no event records who added it."
    last = max(label_events, key=lambda e: parse_time(e["at"]))
    if last["actor"].lower() not in reviewers:
        return False, (f"The `{LABEL}` label was added by `{last['actor']}`, who is not "
                       f"in DESK_REVIEWERS. Remove it; a reviewer adds it by hand.")
    fresh = changed_since(last["at"])
    if fresh is None:
        return False, "Cannot read this workflow's run history, so the label cannot count."
    ok, why = fresh
    if not ok:
        return False, why
    return True, f"Desk-reviewed by `{last['actor']}`: {why}."


# --------------------------------------------------------------------------- #
# Reading the facts: local git for a preview, the GitHub API for the check
# --------------------------------------------------------------------------- #
def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def local_changes(base: str, head: str) -> list[tuple[str, list[str] | None]]:
    rng = f"{base}...{head}"
    paths = [p for p in git("diff", "--no-renames", "--name-only", "-z", rng).split("\0") if p]
    out = []
    for p in paths:
        wanted = p.startswith(".github/workflows/") or CHAPTER.fullmatch(p)
        lines = changed_lines(git("diff", "--no-renames", "-U0", rng, "--", p)) if wanted else []
        out.append((p, lines))
    return out


def local_reader(base: str, head: str):
    """Read a file at the merge base and at the head, from local git."""
    merge_base = git("merge-base", base, head).strip()

    def read(path: str) -> tuple[str, str]:
        return git("show", f"{merge_base}:{path}"), git("show", f"{head}:{path}")
    return read


def gh_api(path: str, jq: str, paginate: bool = False) -> list[str]:
    cmd = ["gh", "api", "-H", "Accept: application/vnd.github+json", path, "--jq", jq]
    if paginate:
        cmd.insert(2, "--paginate")
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"gh api {path}: {res.stderr.strip()}")
    return [line for line in res.stdout.splitlines() if line.strip()]


SHA = re.compile(r"[0-9a-f]{40}")


def api_reader(repo: str, base_sha: str, head_sha: str):
    """Read a chapter file at the merge base and at the head, through the API.

    Only a path the chapter patterns accept and a full commit SHA ever reach
    the URL, so a file name chosen by the pull request cannot steer the call."""
    def raw(path: str, ref: str) -> str:
        if not (CHAPTER.fullmatch(path) or NOTEBOOK.fullmatch(path)) or not SHA.fullmatch(ref):
            raise ValueError("not a chapter file at a commit")
        res = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github.raw+json",
                              f"repos/{repo}/contents/{path}?ref={ref}"], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip()[:200])
        return res.stdout

    merge_base: list[str] = []

    def read(path: str) -> tuple[str, str]:
        if not (CHAPTER.fullmatch(path) or NOTEBOOK.fullmatch(path)):
            raise ValueError("not a chapter file")
        if not merge_base:
            if not (SHA.fullmatch(base_sha) and SHA.fullmatch(head_sha)):
                raise ValueError("the base or head is not a commit SHA")
            merge_base.append(gh_api(f"repos/{repo}/compare/{base_sha}...{head_sha}",
                                     ".merge_base_commit.sha")[0].strip())
        return raw(path, merge_base[0]), raw(path, head_sha)
    return read


def api_facts(repo: str, pr: int, head_sha: str) -> dict:
    meta = json.loads(gh_api(f"repos/{repo}/pulls/{pr}",
                             "{head: .head.sha, base: .base.sha, n: .changed_files, labels: [.labels[].name],"
                             " created: .created_at, head_ref: .head.ref, head_repo: .head.repo.full_name}")[0])
    files = [json.loads(line) for line in gh_api(
        f"repos/{repo}/pulls/{pr}/files?per_page=100",
        ".[] | {filename, previous_filename, patch}", paginate=True)]
    changes = []
    for f in files:
        lines = changed_lines(f.get("patch"))
        changes.append((f["filename"], lines))
        if f.get("previous_filename"):
            changes.append((f["previous_filename"], lines))
    events = [json.loads(line) for line in gh_api(
        f"repos/{repo}/issues/{pr}/events?per_page=100",
        f'.[] | select(.event == "labeled" and .label.name == "{LABEL}") '
        '| {actor: .actor.login, at: .created_at}', paginate=True)]
    base_changes = gh_api(f"repos/{repo}/issues/{pr}/events?per_page=100",
                          '.[] | select(.event == "base_ref_changed") | .created_at',
                          paginate=True)

    def changed_since(label_at: str):
        """Runs of this workflow since the pull request was opened, read through
        the API; None if they cannot be read, so the gate fails closed."""
        try:
            runs = [json.loads(line) for line in gh_api(
                f"repos/{repo}/actions/workflows/risk-gate.yml/runs"
                f"?event=pull_request_target&per_page=100&created={quote('>=' + meta['created'])}",
                ".workflow_runs[] | {event, path, title: .display_title, at: .created_at,"
                " sha: .head_sha, ref: .head_branch, repo: .head_repository.full_name}",
                paginate=True)]
        except RuntimeError:
            return None
        head = {"sha": head_sha, "ref": meta["head_ref"], "repo": meta["head_repo"]}
        return label_freshness(label_at, runs, base_changes, pr, head)

    return {"meta": meta, "changes": changes, "nfiles": len(files), "events": events,
            "changed_since": changed_since, "read": api_reader(repo, meta["base"], head_sha)}


def report(lines: list[str]) -> None:
    text = "\n".join(lines) + "\n"
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(text)


def arg(argv: list[str], name: str, default: str | None = None) -> str | None:
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("classify", "gate"):
        print(__doc__)
        return 2
    if argv[0] == "classify":
        base, head = arg(argv, "--base", "origin/main"), arg(argv, "--head", "HEAD")
        cls, reasons = classify(local_changes(base, head), local_reader(base, head))
        report([f"risk class: {cls.upper()}"] + [f"- {r}" for r in reasons])
        return 0

    repo, pr, head_sha = arg(argv, "--repo"), int(arg(argv, "--pr", "0")), os.environ.get("HEAD_SHA", "")
    try:
        facts = api_facts(repo, pr, head_sha)
    except Exception as exc:  # noqa: BLE001
        report(["## risk-gate: FAILED CLOSED", "", f"Could not read the pull request: {exc}"])
        return 1
    meta = facts["meta"]
    if meta["head"] != head_sha:
        report(["## risk-gate: stale run", "",
                "The pull request has moved on to a newer commit; that commit has its own run."])
        return 1
    if facts["nfiles"] < meta["n"]:   # the files API stops at 3000; unseen means high
        facts["changes"].append(("(files beyond the API limit)", None))
    cls, reasons = classify(facts["changes"], facts["read"])
    shown = reasons[:25] + ([f"... and {len(reasons) - 25} more"] if len(reasons) > 25 else [])
    if cls == "low":
        report(["## risk-gate: LOW risk, may merge from a phone once CI is green", "",
                f"{meta['n']} file(s), all documentation, logs, or chapter prose without numbers."])
        return 0
    ok, why = label_verdict(meta["labels"], facts["events"],
                            reviewers_from(os.environ.get("DESK_REVIEWERS")), facts["changed_since"])
    report([f"## risk-gate: HIGH risk, {'released' if ok else 'held for a desk review'}", "",
            why, "", "Why it is high:"] + [f"- {r}" for r in shown])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
