"""The risk-gate rules (issue #6, D-0019), tested on synthetic pull requests.

The classifier and the label verdict are pure functions of a file list and a
few timestamps, so every rule is tested here without the GitHub API: what is
low, what is high, and each way a desk-reviewed label can fail to count.
"""
from __future__ import annotations

import importlib.util
import pathlib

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
    for path in ["code/03_analyze.py", "data/clean/panel.csv", "tables/estimates.tex",
                 "figures/fig1.pdf", "scripts/checks/style.py", ".github/workflows/x.yml",
                 ".claude/settings.json", ".githooks/pre-commit", "submission/manuscript.tex"]:
        assert cls((path, [])) == "high", path


def test_unlisted_files_are_high():
    for path in ["CLAUDE.md", "AGENTS.md", "requirements.txt", "references.bib",
                 ".python-version", "new_tool.sh", "docs.md"]:
        assert cls((path, [])) == "high", path


def test_readme_inside_a_high_folder_is_high():
    assert cls((".claude/commands/README.md", [])) == "high"
    assert cls(("tables/README.md", [])) == "high"


def test_manuscript_prose_without_digits_is_low():
    assert cls(("manuscript.tex", ["The estimate is large between countries.",
                                   "and small within them."])) == "low"


def test_manuscript_line_with_a_number_is_high():
    assert cls(("manuscript.tex", ["an elasticity of 1.625 between countries"])) == "high"
    # removing a number is a change to a number
    assert cls(("appendix.tex", ["\\input{tables/tab2_levels.tex}"])) == "high"


def test_manuscript_without_patch_text_is_high():
    assert cls(("manuscript.tex", None)) == "high"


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
def test_latex_command_beyond_prose_is_high():
    for line in ["\\input{tables/extra}", "\\renewcommand{\\x}{y}", "\\def\\x{y}",
                 "\\immediate\\write18{rm -rf x}", "see \\betaBetweenFullCommon here"]:
        assert cls(("manuscript.tex", [line])) == "high", line


def test_prose_commands_stay_low():
    assert cls(("manuscript.tex", ["as \\citet{solow} argues, see \\ref{sec:data}",
                                   "an \\emph{elasticity} \\footnote{Plain words.}"])) == "low"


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


def test_prose_problem_fails_closed_on_what_it_does_not_understand():
    assert R.prose_problem("as \\citet{solow} argues, 50\\% of it \\\\ ends") is None
    for line in ["^^5cinput{x}", "a\x00b", "zero\u200bwidth", "\\catcode`\\@=11",
                 "a \\! b", "trailing \\"]:
        assert R.prose_problem(line), line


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
