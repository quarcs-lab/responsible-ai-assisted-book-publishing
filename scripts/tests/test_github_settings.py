"""The GitHub settings script and the ruleset it applies (issue #16).

The ruleset must name real checks: a required check that never runs leaves
every pull request waiting forever, and a check left out is a gate nobody
enforces. The script must change nothing unless the owner names a step.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "admin" / "github_settings.sh"
DIFF = ROOT / "scripts" / "admin" / "ruleset_diff.py"
RULESET = json.loads((ROOT / ".github" / "rulesets" / "main.json").read_text())
GITHUB_ACTIONS_APP = 15368          # the app that reports check runs of workflows

# Jobs that run on every pull request yet are deliberately not required.
NOT_REQUIRED = {
    "pip-audit": "a new advisory against a pinned package would block every "
                 "unrelated pull request; it reports on each one and weekly",
}

WRITES = re.compile(r"-X (PUT|PATCH|POST|DELETE)|\blabel create\b|\bvariable set\b")


def every_pull_request_jobs() -> set[str]:
    """Job ids of the workflows that run on every pull request, read without
    a YAML library: an `on:` block with pull_request or pull_request_target
    and no path or branch filter under it."""
    jobs: set[str] = set()
    for wf in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        text = wf.read_text()
        on = re.search(r"^on:\n((?:[ #].*\n|\n)*)", text, re.M)
        trigger = on and re.search(
            r"^  (?:pull_request|pull_request_target):.*\n((?:    .*\n)*)", on.group(1), re.M)
        if not trigger or re.search(r"\b(paths|paths-ignore|branches|branches-ignore):", trigger.group(1)):
            continue
        block = re.search(r"^jobs:\n((?:[ #].*\n|\n)*)", text, re.M).group(1)
        jobs |= set(re.findall(r"^  ([A-Za-z0-9_-]+):\s*$", block, re.M))
    return jobs


def required_checks() -> list[dict]:
    rule = next(r for r in RULESET["rules"] if r["type"] == "required_status_checks")
    return rule["parameters"]["required_status_checks"]


def test_every_required_check_is_a_job_that_runs_on_every_pull_request():
    jobs = every_pull_request_jobs()
    assert {"tests", "checks", "risk-gate"} <= jobs, jobs      # the reader works
    missing = {c["context"] for c in required_checks()} - jobs
    assert not missing, f"required checks that no pull request runs: {missing}"


def test_every_job_of_every_pull_request_is_required_or_excused():
    required = {c["context"] for c in required_checks()}
    unaccounted = every_pull_request_jobs() - required - set(NOT_REQUIRED)
    assert not unaccounted, f"jobs neither required nor in NOT_REQUIRED: {unaccounted}"
    assert not required & set(NOT_REQUIRED)


def test_required_checks_come_from_github_actions():
    assert all(c["integration_id"] == GITHUB_ACTIONS_APP for c in required_checks())


def test_ruleset_has_no_bypass_and_guards_the_default_branch():
    assert RULESET["name"] == "main"
    assert RULESET["enforcement"] == "active"
    assert RULESET["bypass_actors"] == []
    assert RULESET["conditions"]["ref_name"]["include"] == ["~DEFAULT_BRANCH"]
    types = {r["type"] for r in RULESET["rules"]}
    assert {"deletion", "non_fast_forward", "pull_request", "required_status_checks"} <= types
    pr = next(r for r in RULESET["rules"] if r["type"] == "pull_request")["parameters"]
    assert pr["allowed_merge_methods"] == ["merge"]
    assert pr["required_review_thread_resolution"] is True


@pytest.fixture
def fake_gh(tmp_path):
    """A gh that records its arguments and answers every read with nothing."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "gh.log"
    gh = bin_dir / "gh"
    gh.write_text('#!/bin/sh\nprintf \'%s\\n\' "$*" >> "$GH_LOG"\nexit 0\n')
    gh.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "GH_LOG": str(log)}

    def run(*args):
        result = subprocess.run(["bash", str(SCRIPT), "--repo", "o/r", "--login", "owner", *args],
                                capture_output=True, text=True, env=env, timeout=60)
        calls = log.read_text().splitlines() if log.exists() else []
        return result, calls
    return run


def test_plan_prints_every_step_and_writes_nothing(fake_gh):
    result, calls = fake_gh("plan")
    assert result.returncode == 0, result.stderr
    assert not [c for c in calls if WRITES.search(c)], calls
    out = result.stdout
    for step in ("labels", "variables", "merge", "actions", "dependabot", "ruleset"):
        assert f"[{step}]" in out
    assert "sha_pinning_required=true" in out
    assert "default_workflow_permissions=read" in out
    assert "repos/o/r/rulesets" in out and "main.json" in out
    assert "nothing was changed" in out


def test_apply_runs_only_the_named_step(fake_gh):
    result, calls = fake_gh("apply", "merge")
    assert result.returncode == 0, result.stderr
    writes = [c for c in calls if WRITES.search(c)]
    assert len(writes) == 1 and writes[0].startswith("api -X PATCH repos/o/r ")
    assert "allow_squash_merge=false" in writes[0]


def test_apply_labels_creates_each_label_of_the_file(fake_gh):
    names = re.findall(r"^- name: (.+)$", (ROOT / ".github" / "labels.yml").read_text(), re.M)
    result, calls = fake_gh("apply", "labels")
    assert result.returncode == 0, result.stderr
    created = [c for c in calls if c.startswith("label create ")]
    assert len(created) == len(names)
    assert all("--force" in c for c in created)


def test_ruleset_is_created_when_absent(fake_gh):
    result, calls = fake_gh("apply", "ruleset")
    assert result.returncode == 0, result.stderr
    assert any(c.startswith("api -X POST repos/o/r/rulesets ") for c in calls)


@pytest.mark.parametrize("args", [("apply",), ("apply", "all"), ("apply", "nope"), ("plan", "merge"), ()])
def test_bad_usage_changes_nothing(fake_gh, args):
    result, calls = fake_gh(*args)
    assert result.returncode == 2
    assert calls == []


def test_ruleset_diff_ignores_what_github_adds_and_sees_a_change():
    live = json.loads(json.dumps(RULESET))
    live.update({"id": 1, "source": "o/r", "created_at": "x", "_links": {}})
    for rule in live["rules"]:
        if rule["type"] == "pull_request":
            rule["parameters"]["automatic_copilot_code_review_enabled"] = False
    same = subprocess.run([sys.executable, "-I", str(DIFF), str(ROOT / ".github/rulesets/main.json")],
                          input=json.dumps(live), capture_output=True, text=True)
    assert same.stdout.strip() == "same"
    live["bypass_actors"] = [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}]
    live["rules"] = [r for r in live["rules"] if r["type"] != "deletion"]
    changed = subprocess.run([sys.executable, "-I", str(DIFF), str(ROOT / ".github/rulesets/main.json")],
                             input=json.dumps(live), capture_output=True, text=True)
    assert "bypass_actors" in changed.stdout and "rule deletion missing" in changed.stdout
