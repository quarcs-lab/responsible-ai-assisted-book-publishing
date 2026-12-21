"""The risk-gate rules (issue #6, D-0019), tested on synthetic pull requests.

The classifier and the label verdict are pure functions of a file list and a
few timestamps, so every rule is tested here without the GitHub API: what is
low, what is high, and each way a desk-reviewed label can fail to count.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("risk_gate", ROOT / "scripts/checks/risk_gate.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)


def cls(*changes):
    return R.classify(list(changes))[0]


# ---------------------------------------------------------------- classes ---
def test_docs_and_logs_are_low():
    assert cls(("docs/guide/README.md", []), ("LOG.md", []), ("DECISIONS.md", []),
               ("README.md", [])) == "low"


def test_no_change_is_low():
    assert cls() == "low"


def test_code_data_outputs_and_settings_are_high():
    for path in ["code/new_stage.py", "data/ch01/fig1.csv", "src/ch01-intro.qmd",
                 "notebooks/ch01-intro.ipynb", "companions/quizzes/banks/ch01.yml",
                 "site/_quarto.yml", "hub/index.qmd", "book.yml",
                 "scripts/checks/style.py", ".github/workflows/x.yml",
                 ".claude/settings.json", ".githooks/pre-commit"]:
        assert cls((path, [])) == "high", path


def test_unlisted_files_are_high():
    for path in ["CLAUDE.md", "AGENTS.md", "requirements.txt", "references.bib",
                 ".python-version", "new_tool.sh", "docs.md"]:
        assert cls((path, [])) == "high", path


def test_readme_inside_a_high_folder_is_high():
    assert cls((".claude/commands/README.md", [])) == "high"
    assert cls(("notebooks/README.md", [])) == "high"


def test_a_chapter_edit_is_high_without_a_reader():
    # a chapter source mixes prose with code cells, and a diff hunk alone
    # cannot tell which side of a fence a line is on
    assert cls(("src/ch01-intro.qmd", ["The estimate is large between countries."])) == "high"


# ------------------------------------------------- prose-only chapters (#13) ---
SRC = ("---\ntitle: \"Intro\"\n---\n\n# Intro\n\nCapital grows.\n\n```{python}\nx = 1\nprint(x)\n```\n\n"
       "It stops growing.\n")
PROSE = SRC.replace("It stops growing.", "It stops growing, in the end.")


def notebook(markdown="It stops growing.", source_hash="aaa", outputs=None, extra=None):
    nb = {"nbformat": 4, "nbformat_minor": 5,
          "metadata": {"book": {"slug": "ch01-intro", "executed_from": "aaa",
                                "freshness": {"source": source_hash, "lock": "l", "tools": "t"}},
                       **(extra or {})},
          "cells": [{"cell_type": "markdown", "id": "m000", "metadata": {}, "source": "# 1. Intro"},
                    {"cell_type": "code", "id": "c000", "metadata": {}, "source": "x = 1\nprint(x)",
                     "execution_count": 1,
                     "outputs": outputs if outputs is not None else [
                         {"output_type": "stream", "name": "stdout", "text": "1\n"}]},
                    {"cell_type": "markdown", "id": "m001", "metadata": {}, "source": markdown}]}
    return json.dumps(nb)


def reader(files):
    def read(path):
        if path not in files:
            raise RuntimeError("404 Not Found")
        return files[path]
    return read


PAIR = {"src/ch01-intro.qmd": (SRC, PROSE),
        "notebooks/ch01-intro.ipynb": (notebook(), notebook("It stops growing, in the end.", "bbb"))}
PAIR_CHANGES = [("src/ch01-intro.qmd", ["It stops growing.", "It stops growing, in the end."]),
                ("notebooks/ch01-intro.ipynb", [])]


def test_a_prose_only_chapter_edit_and_its_notebook_are_low():
    assert R.classify(PAIR_CHANGES, reader(PAIR)) == ("low", [])


def test_a_prose_only_source_alone_is_low():
    # its stale notebook is the notebook gate's to refuse, which CI runs
    assert R.classify(PAIR_CHANGES[:1], reader(PAIR))[0] == "low"


@pytest.mark.parametrize("head,lines,why", [
    (SRC.replace("x = 1", "x = 2"), ["x = 1", "x = 2"], "a code cell, a metadata block or the front matter changed"),
    (SRC.replace('title: "Intro"', 'title: "Start"'), ['title: "Intro"', 'title: "Start"'],
     "a code cell, a metadata block or the front matter changed"),
    (SRC.replace("It stops growing.", "It stops growing in 2030."),
     ["It stops growing.", "It stops growing in 2030."], "a changed line holds a digit"),
    (SRC.replace("It stops growing.", "It stops.\n\n```{python}\ny = 0\n```\n"),
     ["```{python}", "y = 0", "```"], "a code cell, a metadata block or the front matter changed"),
])
def test_a_chapter_edit_that_is_not_prose_alone_is_high(head, lines, why):
    c, reasons = R.classify([("src/ch01-intro.qmd", lines)], reader({"src/ch01-intro.qmd": (SRC, head)}))
    assert c == "high" and why in reasons[0]


@pytest.mark.parametrize("line", [
    "It stops growing <script>alert('x')</script>.",
    "It stops growing <!-- cell -->",
    "It stops growing, see `{python} k_star`.",
    "It stops growing {{< include other.qmd >}}.",
    "It stops growing, as [the notes](https://example.org/x) say.",
    "[notes]: https://example.org/x",
    "It stops growing [here]{.hidden}.",
    "::: {.callout-note}",
    "It stops, $\\href{https://example.org}{growing}$.",
    "---",
    "...",
    "| It | stops |",
    "> It stops growing.",
])
def test_a_changed_line_with_active_markup_is_high(line):
    head = SRC.replace("It stops growing.", "It stops growing.\n" + line)
    c, reasons = R.classify([("src/ch01-intro.qmd", [line])], reader({"src/ch01-intro.qmd": (SRC, head)}))
    assert c == "high" and "markup a phone cannot check" in reasons[0], line


def test_plain_prose_with_math_emphasis_and_a_citation_stays_low():
    line = "It stops growing once *investment* equals wear, $s y = d k$, as @solow1956 showed."
    head = SRC.replace("It stops growing.", line)
    assert R.classify([("src/ch01-intro.qmd", ["It stops growing.", line])],
                      reader({"src/ch01-intro.qmd": (SRC, head)})) == ("low", [])


@pytest.mark.parametrize("line,why", [
    ("It grows, $\\input{secrets}$.", "\\input"),
    ("It grows, $\\color{red}{k}$.", "\\color"),
    ("It grows, $\\newcommand{\\k}{y}$.", "\\newcommand"),
    ("It grows, $\\def\\k{y}$.", "\\def"),
    ("## Intro {#sec-intro}", "outside plain prose"),
    ("As [@solow1956](page.html) argued.", "outside plain prose"),
    (":::", "block marker"),
    ("It grows at rate $g.", "does not close"),
    ("It grows \u202e quietly.", "control"),
    ("See https://example.org for more.", "web address"),
    ("It grows&nbsp;fast.", "outside plain prose"),
    ("It grows \\emph{fast}.", "outside plain prose"),
    ("[CITE]: javascript:alert()", "link scheme"),
    ("[CITE]: see the notes", "outside plain prose"),        # a bracket that only says CITE
    ("See [CITE] now.", "outside plain prose"),
    ("[@solow1956]: javascript:alert()", "link scheme"),
    ("[@solow1956]: see the notes", "outside plain prose"),  # a reference definition
    ("Write to mailto:someone today.", "link scheme"),
    ("See //example.org today.", "link scheme"),
    ("It grows\x00 quietly.", "control"),
    ("It grows\u200b quietly.", "control"),
    ("As shown [see <img src=x onerror=alert()> @solow1956].", "outside plain prose"),   # a prefix is rendered
    ("As shown [@solow1956, <b>here</b>].", "outside plain prose"),                    # and so is a suffix
    ("As shown [see `code` @solow1956].", "outside plain prose"),
    ("As shown [see https://example.org @solow1956].", "web address"),
    ("As shown [see {{< meta x >}} @solow1956].", "outside plain prose"),
])
def test_anything_off_the_prose_allowlist_is_high(line, why):
    assert why in R.prose_problem(line), line


@pytest.mark.parametrize("line", [
    "@fig-3 shows it.",                        # a cross-reference is not a citation
    "As argued [see @solow1956, ch. 3].",      # a locator is a number in the text
    "Write to a@b2020.org.",                   # an address is not a citation
])
def test_only_a_citation_key_may_hold_a_digit(line):
    assert R.prose_problem(line) == "a digit", line


@pytest.mark.parametrize("line", [
    "",
    "## The model",
    "- Capital grows, and output follows.",
    "**The question.** Why does capital stop growing?",
    "As argued [see @solow1956; @swan1956], and @mankiw1992 agree.",
    "As argued [see *the* original paper by @solow1956, and later work].",
    "@fig-growth shows it, with $\\alpha$ and $\\frac{s}{n + \\delta}$ and $k^{\\alpha}$.",
    "¿Por qué crece? «Porque sí» — dijo Solow…",
    "Note: capital stops growing when investment equals wear.",
    "title: a line that reads like a key is prose outside a metadata block",
])
def test_plain_prose_passes_the_allowlist(line):
    assert R.prose_problem(line) is None, line


def test_citation_keys_are_the_ones_the_references_gate_reads():
    line = "As [see @solow1956; -@swan1956, p. 4] and @mankiw1992 say, @fig-growth shows it; a@b2020.org."
    spec_q = importlib.util.spec_from_file_location("qmd", ROOT / "scripts/checks/qmd.py")
    Q = importlib.util.module_from_spec(spec_q)
    spec_q.loader.exec_module(Q)
    stripped = R.strip_citations(line)
    assert sorted(set(Q.citation_keys(line))) == ["mankiw1992", "solow1956", "swan1956"]
    assert stripped.count(R.CITED) == 3
    assert all(k not in stripped for k in Q.citation_keys(line))
    assert "@fig-growth" in stripped and "a@b2020.org" in stripped


def test_a_fence_closes_only_on_its_own_kind_and_length():
    base = "Prose.\n\n````{python}\nx = 1\n```\nprint(x)\n````\n\nMore prose.\n"
    head = base.replace("print(x)", "print(y)")
    assert R.qmd_frame(base) != R.qmd_frame(head)
    tilde = "~~~{python}\nx = 1\n```\nprint(x)\n~~~\n"
    assert len(R.qmd_frame(tilde)) == 1 and "print(x)" in R.qmd_frame(tilde)[0]


def edit(base, old, new):
    head = base.replace(old, new)
    return R.chapter_edit(base, head, [old, new])


def test_a_fence_either_reader_sees_is_never_prose():
    # four spaces: CommonMark reads an indented block, a looser reader a fence
    base = "Prose.\n\n- A step:\n\n    ```{python}\n    x = a\n    ```\n\nMore prose.\n"
    assert "a code cell" in edit(base, "    x = a", "    x = b")
    assert edit(base, "More prose.", "More words.") is None


def test_a_block_pandoc_could_read_as_metadata_is_never_prose():
    base = "Prose.\n\n---\ntitle: A\n---\n\nMore prose.\n"
    assert "a metadata block" in edit(base, "title: A", "title: B")
    assert edit(base, "More prose.", "More words.") is None
    rule = "Prose.\n\n---\n\nMore prose.\n"   # a rule with a blank line after it is not metadata
    assert edit(rule, "More prose.", "More words.") is None
    assert "a metadata block" in edit(rule, "---\n\nMore", "---\nMore")


def test_an_indented_rule_never_ends_a_metadata_block_early():
    # Pandoc ignores the indented --- and reads author: as metadata; so must the gate
    base = "Prose.\n\n---\ntitle: A\n  ---\nauthor: someone\n---\n\nMore prose.\n"
    assert "a metadata block" in edit(base, "author: someone", "author: another")
    assert edit(base, "More prose.", "More words.") is None


def test_only_markdown_under_docs_is_low():
    assert cls(("docs/guide/new.md", [])) == "low"
    for path in ["docs/page.qmd", "docs/tool.js", "docs/style.css", "docs/filter.lua"]:
        assert cls((path, [])) == "high", path


def test_a_chapter_without_a_patch_is_high():
    c, reasons = R.classify([("src/ch01-intro.qmd", None)], reader(PAIR))
    assert c == "high" and "no patch text" in reasons[0]


@pytest.mark.parametrize("head,why", [
    (notebook("It stops growing, in the end.", "bbb", outputs=[]), "a code cell, an output"),
    (notebook("It stops growing, in the end.", "bbb", extra={"colab": {"x": 1}}),
     "its metadata changed beyond the source hash"),
    ("{not json", "does not parse"),
    (notebook("It stops growing, in the end.", "bbb").replace(
        '"source": "It stops growing, in the end."',
        '"source": "It stops growing, in the end.", "attachments": {"x.png": {"image/png": "AA=="}}'),
     "a cell setting changed"),
    (json.dumps({**json.loads(notebook("x", "bbb")),
                 "cells": json.loads(notebook("x", "bbb"))["cells"] + [
                     {"cell_type": "markdown", "id": "m002", "metadata": {}, "source": "More."}]}),
     "a cell was added or removed"),
])
def test_a_notebook_that_changed_beyond_its_prose_is_high(head, why):
    files = {**PAIR, "notebooks/ch01-intro.ipynb": (notebook(), head)}
    c, reasons = R.classify(PAIR_CHANGES, reader(files))
    assert c == "high" and len(reasons) == 1 and why in reasons[0]


def test_a_notebook_without_its_chapter_source_is_high():
    c, reasons = R.classify(PAIR_CHANGES[1:], reader(PAIR))
    assert c == "high" and "changed without its chapter source" in reasons[0]


def test_a_chapter_that_cannot_be_read_is_high():
    c, reasons = R.classify([("src/ch09-new.qmd", ["A new chapter."])], reader({}))
    assert c == "high" and "could not be read" in reasons[0] and "404" in reasons[0]


def test_other_high_files_stay_high_beside_a_prose_edit():
    c, reasons = R.classify(PAIR_CHANGES + [("code/02_notebooks.py", [])], reader(PAIR))
    assert c == "high" and len(reasons) == 1 and "code/02_notebooks.py" in reasons[0]


def test_a_path_outside_the_chapter_patterns_never_reaches_the_reader():
    read = reader({})
    for path in ["src/../book.yml", "src/sub/ch01.qmd", "notebooks/ch01-intro.ipynb.bak", "src/CH01.qmd"]:
        assert R.classify([(path, [])], read)[0] == "high", path


@pytest.mark.parametrize("base,path", [
    ("0" * 40, "src/../book.yml"),                    # not a chapter path
    ("0" * 40, "src/ch01-intro.qmd?ref=main"),        # a query smuggled into the path
    ("main", "src/ch01-intro.qmd"),                   # a branch name, not a commit
])
def test_the_api_reader_refuses_before_any_call(base, path):
    with pytest.raises(ValueError):
        R.api_reader("o/r", base, "1" * 40)(path)


def test_the_local_preview_reads_both_versions(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    run = lambda *a: subprocess.run(["git", *a], check=True, capture_output=True)  # noqa: E731
    run("init", "-q", "-b", "main")
    run("config", "user.email", "t@example.org")
    run("config", "user.name", "Test")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "ch01-intro.qmd").write_text(SRC)
    run("add", ".")
    run("commit", "-q", "-m", "base")
    run("switch", "-q", "-c", "edit")
    (tmp_path / "src" / "ch01-intro.qmd").write_text(PROSE)
    run("commit", "-q", "-am", "prose")
    assert R.classify(R.local_changes("main", "edit"), R.local_reader("main", "edit")) == ("low", [])
    (tmp_path / "src" / "ch01-intro.qmd").write_text(PROSE.replace("x = 1", "x = 3"))
    run("commit", "-q", "-am", "code")
    assert R.classify(R.local_changes("main", "edit"), R.local_reader("main", "edit"))[0] == "high"


def test_one_high_file_makes_the_whole_pr_high():
    c, reasons = R.classify([("docs/a.md", []), ("code/01_build.py", [])])
    assert c == "high" and len(reasons) == 1 and "code/01_build.py" in reasons[0]


def test_changed_lines_reads_hunks_only():
    patch = "@@ -1,2 +1,2 @@\n-old 1\n+new\n context 3\n"
    assert R.changed_lines(patch) == ["old 1", "new"]
    git_patch = "diff --git a/m.tex b/m.tex\n--- a/m.tex\n+++ b/m.tex\n@@ -1 +1 @@\n-a\n+b\n"
    assert R.changed_lines(git_patch) == ["a", "b"]
    assert R.changed_lines(None) is None


# ------------------------------------------------------------------ label ---
OWNER = {"owner"}
LABEL_AT = "2026-12-17T11:00:00Z"


def nothing_changed(_label_at):
    return True, "the label was given to the current head, and nothing moved since"


def verdict(labels=("desk-reviewed",), events=None, reviewers=OWNER, changed_since=nothing_changed):
    if events is None:
        events = [{"actor": "owner", "at": LABEL_AT}]
    return R.label_verdict(list(labels), events, reviewers, changed_since)


def test_label_by_reviewer_with_nothing_after_passes():
    assert verdict()[0] is True


def test_no_label_fails():
    ok, why = verdict(labels=())
    assert not ok and "add the `desk-reviewed` label" in why


def test_label_by_a_bot_fails():
    ok, why = verdict(events=[{"actor": "claude[bot]", "at": LABEL_AT}])
    assert not ok and "not in DESK_REVIEWERS" in why


def test_the_last_labeler_counts():
    events = [{"actor": "owner", "at": "2026-12-17T11:00:00Z"},
              {"actor": "github-actions[bot]", "at": "2026-12-17T12:00:00Z"}]
    assert verdict(events=events)[0] is False


def test_a_stale_label_fails():
    ok, why = verdict(changed_since=lambda at: (False, "Commits arrived after the label."))
    assert not ok and "arrived after" in why


def test_empty_reviewer_list_fails_closed():
    ok, why = verdict(reviewers=set())
    assert not ok and "DESK_REVIEWERS" in why


def test_unreadable_history_fails_closed():
    assert verdict(changed_since=lambda at: None)[0] is False


def test_reviewers_parse_and_compare_case_insensitively():
    assert R.reviewers_from("@Owner, second  third") == {"owner", "second", "third"}
    assert R.reviewers_from(None) == set()
    assert verdict(events=[{"actor": "OWNER", "at": LABEL_AT}])[0] is True


# ------------------------------------------------- fourth-review additions ---
def test_workflow_that_names_the_gate_is_flagged():
    c, reasons = R.classify([(".github/workflows/fake.yml", ["  risk-gate:"])])
    assert c == "high" and "may come from this pull request" in reasons[0]


HEAD = "a" * 40
OLD = "b" * 40
PR_HEAD = {"sha": HEAD, "ref": "claude/task", "repo": "org/repo"}


def gate_run(action, at, sha=HEAD, pr=7, event="pull_request_target",
             path=".github/workflows/risk-gate.yml", ref="claude/task", repo="org/repo"):
    """A run as the API reports it: sha, ref and repo are set by GitHub."""
    return {"event": event, "path": path, "at": at, "title": f"risk-gate #{pr} {action}",
            "sha": sha, "ref": ref, "repo": repo}


LABELED = gate_run("labeled", "2026-12-17T11:00:02Z")


def fresh(runs, base_changes=(), head=PR_HEAD):
    return R.label_freshness(LABEL_AT, runs, list(base_changes), 7, head)


def test_label_after_a_recorded_push_of_the_head_is_fresh():
    assert fresh([gate_run("synchronize", "2026-12-17T10:00:00Z"), LABELED])[0] is True


def test_a_push_after_the_label_voids_it():
    runs = [gate_run("synchronize", "2026-12-17T10:00:00Z"), LABELED,
            gate_run("synchronize", "2026-12-17T12:00:00Z", sha=OLD)]
    ok, why = fresh(runs, head={**PR_HEAD, "sha": OLD})
    assert not ok and "arrived after" in why


def test_force_push_back_to_the_reviewed_commit_still_voids_it():
    """Head H reviewed at 11:00; pushed away to O, then back to H at 12:00."""
    runs = [gate_run("synchronize", "2026-12-17T10:00:00Z"), LABELED,
            gate_run("synchronize", "2026-12-17T11:30:00Z", sha=OLD),
            gate_run("synchronize", "2026-12-17T12:00:00Z")]
    assert fresh(runs)[0] is False


def test_an_unrecorded_push_is_caught_by_the_run_the_label_started():
    """No synchronize run for the new head (an outage, a skipped run): the
    labeled run still recorded the old head, and the current run the new one."""
    runs = [gate_run("synchronize", "2026-12-17T10:00:00Z"),
            gate_run("labeled", "2026-12-17T11:00:02Z", sha=OLD),
            gate_run("edited", "2026-12-17T12:00:00Z")]
    assert fresh(runs)[0] is False


def test_the_latest_push_before_the_label_decides_not_any_earlier_one():
    """H pushed, then O pushed (reviewed as O), head back to H unrecorded."""
    runs = [gate_run("opened", "2026-12-17T09:00:00Z"),
            gate_run("synchronize", "2026-12-17T10:00:00Z", sha=OLD), LABELED]
    ok, why = fresh(runs)
    assert not ok and "last recorded push" in why


def test_a_tie_in_time_fails_closed():
    tie_label = [gate_run("synchronize", "2026-12-17T10:00:00Z"),
                 gate_run("synchronize", LABEL_AT, sha=OLD)]
    assert fresh(tie_label)[0] is False
    tie_push = [gate_run("synchronize", "2026-12-17T10:00:00Z"),
                gate_run("synchronize", "2026-12-17T10:00:00Z", sha=OLD), LABELED]
    assert fresh(tie_push)[0] is False


def test_no_recorded_push_or_no_labeled_run_fails_closed():
    assert fresh([LABELED])[0] is False
    ok, why = fresh([gate_run("synchronize", "2026-12-17T10:00:00Z")])
    assert not ok and "recorded the head when the label" in why


def test_base_change_at_or_after_the_label_voids_it():
    runs = [gate_run("opened", "2026-12-17T09:00:00Z"), LABELED]
    assert fresh(runs, ["2026-12-17T11:30:00Z"])[0] is False
    assert fresh(runs, [LABEL_AT])[0] is False
    assert fresh(runs, ["2026-12-17T10:30:00Z"])[0] is True


def test_runs_of_other_heads_events_or_workflows_are_ignored():
    """Runs the pull request could create or name are not records of its head."""
    base = [gate_run("synchronize", "2026-12-17T10:00:00Z"), LABELED]
    noise = [gate_run("synchronize", "2026-12-17T12:00:00Z", event="pull_request"),
             gate_run("synchronize", "2026-12-17T12:00:00Z", path=".github/workflows/other.yml"),
             gate_run("synchronize", "2026-12-17T12:00:00Z", pr=8),
             gate_run("synchronize", "2026-12-17T12:00:00Z", ref="other-branch"),
             gate_run("synchronize", "2026-12-17T12:00:00Z", repo="fork/repo")]
    assert fresh(base + noise)[0] is True
    # A forged push record cannot stand in for the missing one: it is not this head ref.
    assert fresh([gate_run("synchronize", "2026-12-17T10:00:00Z", ref="x"), LABELED])[0] is False


def test_a_forged_title_from_another_base_only_adds_true_records():
    """A pull request into another branch can run its own copy of the gate and
    title runs "#7 synchronize". With the same head ref, GitHub still records
    the true head on each run, so the forgery cannot hide a later commit."""
    runs = [gate_run("synchronize", "2026-12-17T10:00:00Z"),
            gate_run("labeled", "2026-12-17T11:00:02Z", sha=OLD),       # real: head was O
            gate_run("synchronize", "2026-12-17T10:59:00Z")]           # forged, true sha H
    assert fresh(runs)[0] is False


def test_an_unparseable_title_of_this_pr_fails_closed():
    runs = [gate_run("synchronize", "2026-12-17T10:00:00Z"), LABELED,
            {**gate_run("x", "2026-12-17T10:30:00Z"), "title": "risk-gate #7 Synchronize!"}]
    ok, why = fresh(runs)
    assert not ok and "does not parse" in why


def test_a_missing_head_ref_fails_closed():
    runs = [gate_run("synchronize", "2026-12-17T10:00:00Z"), LABELED]
    assert fresh(runs, head={**PR_HEAD, "repo": None})[0] is False


# ------------------------------------------------------------- the workflow ---
def test_workflow_runs_the_gate_from_the_tip_of_the_base_branch():
    # #28: pull_request.base.sha stays at the base the pull request was opened
    # on, so a pull request older than the gate ran without the script. The
    # checkout must be github.sha (the default-branch tip, where this workflow
    # file came from)
    # and never anything the pull request controls.
    wf = (ROOT / ".github/workflows/risk-gate.yml").read_text()
    refs = [line.split("ref:", 1)[1].strip() for line in wf.splitlines()
            if line.strip().startswith("ref:")]
    assert refs == ["${{ github.sha }}"]
    # and the checkout fetches this repository, not the fork of a pull request
    code = [line.split(" #", 1)[0] for line in wf.splitlines() if not line.strip().startswith("#")]
    assert not any(line.strip().startswith("repository:") for line in code)
