"""A daily digest of open pull requests, posted as one comment on a pinned issue
(issue #10). GitHub emails the comment to everyone subscribed to that issue, so
the state of the repository reaches a phone, and the Claude app, without
opening GitHub.

    python3 scripts/status/digest.py --repo OWNER/NAME            # print only
    python3 scripts/status/digest.py --repo OWNER/NAME --post 42  # comment on #42

For each open pull request it shows the risk class that the risk-gate check
reported (issue #6) and the checks that failed or are still running.
Pull request titles are written by other people, so they are made inert before
they are posted: no mention, no link, no table break, no markup.

Standard library only; GitHub is read through the `gh` command line.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import unicodedata
from datetime import datetime, timezone

GATE = "risk-gate"
LABEL = "desk-reviewed"
MAX_TITLE = 70


def gh_api(path: str, jq: str) -> list[str]:
    out = subprocess.run(["gh", "api", "--paginate", path, "--jq", jq],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"gh api {path} failed: {out.stderr.strip()[:200]}")
    return [line for line in out.stdout.splitlines() if line.strip()]


def inert(text: str) -> str:
    """Text written by others as plain text: one line, at most MAX_TITLE
    characters, with no mention, link, entity, HTML or markup left. Used for
    titles and for check names, which a pull request sets through its own
    workflows. An allowlist: letters, digits and spaces pass; every other ASCII
    character is escaped with a backslash (so `&#64;` stays literal); control
    and format characters are dropped; an @ gets a zero-width space, because
    GitHub mentions survive a backslash."""
    text = "".join(ch for ch in (text or "")
                   if unicodedata.category(ch) not in ("Cc", "Cf") or ch in " \t\n")
    text = " ".join(text.split())
    if len(text) > MAX_TITLE:
        text = text[:MAX_TITLE - 1].rstrip() + "…"
    # GitHub turns bare "https://..." and "www...." into links; a zero-width
    # space inside each breaks that.
    text = re.sub(r"(?i)([a-z][a-z0-9+.-]*)://", "\\1\u200b://", text)
    text = re.sub(r"(?i)\bwww\.", lambda m: m.group(0)[:3] + "\u200b.", text)
    out = []
    for ch in text:
        if ch == "@":
            out.append("@\u200b")
        elif ch.isascii() and not (ch.isalnum() or ch == " "):
            out.append("\\" + ch)
        else:
            out.append(ch)
    return "".join(out)


GATE_PATH = ".github/workflows/risk-gate.yml"


def trusted_gate(app: str | None, runs: list[dict], pr: int, default_branch: str) -> bool:
    """Whether a check named risk-gate is the real one. A pull request can add a
    workflow with a job of that name, so the name alone proves nothing. The
    real gate is a GitHub Actions run of GATE_PATH on pull_request_target for
    this pull request against the default branch, where the base branch, not
    the pull request, supplies the workflow. `runs` are the workflow runs of
    the check suite, each {"path", "event", "prs": [{"number", "base"}]}."""
    return app == "github-actions" and len(runs) == 1 and any(
        r["path"] == GATE_PATH and r["event"] == "pull_request_target"
        and {"number": pr, "base": default_branch} in r["prs"] for r in runs)


def risk(checks: dict[str, str], labels: list[str]) -> str:
    """The class risk-gate reported, in words. `checks` maps a check name to
    its conclusion, to 'pending' while it runs, or, for the gate, to
    'untrusted' when a check of that name came from another workflow."""
    state = checks.get(GATE)
    if state is None:
        return "not classified yet"
    if state == "untrusted":
        return "HIGH, a check named risk-gate came from another workflow"
    if state == "pending":
        return "being classified"
    if state == "success":
        return "HIGH, desk-reviewed" if LABEL in labels else "LOW"
    return "HIGH, waiting for a desk review"


def render(prs: list[dict], now: datetime) -> str:
    """The comment. Each pull request is {"number", "title", "draft", "labels",
    "checks": {name: conclusion or 'pending'}}."""
    lines = [f"**Status, {now:%Y-%m-%d %H:%M} UTC**", ""]
    if not prs:
        lines.append("No open pull requests.")
        return "\n".join(lines) + "\n"
    lines += ["| PR | Title | Risk | Failing checks | Still running |",
              "|---|---|---|---|---|"]
    failing_total = 0
    for pr in sorted(prs, key=lambda p: p["number"]):
        checks = pr["checks"]
        failing = sorted(n for n, c in checks.items()
                         if c not in ("success", "pending", "skipped", "neutral") and n != GATE)
        running = sorted(n for n, c in checks.items() if c == "pending" and n != GATE)
        failing_total += len(failing)
        draft = " (draft)" if pr["draft"] else ""
        lines.append(f"| #{pr['number']}{draft} | {inert(pr['title'])} | "
                     f"{risk(checks, pr['labels'])} | {', '.join(map(inert, failing)) or 'none'} | "
                     f"{', '.join(map(inert, running)) or 'none'} |")
    low = sum(risk(p["checks"], p["labels"]) == "LOW" for p in prs)
    lines += ["", f"{len(prs)} open, {low} low risk, {failing_total} failing checks.",
              "LOW may be merged from the phone once CI is green; HIGH waits for a desk review."]
    return "\n".join(lines) + "\n"


def collect(repo: str) -> list[dict]:
    default_branch = gh_api(f"repos/{repo}", ".default_branch")[0]
    prs = []
    for line in gh_api(f"repos/{repo}/pulls?state=open&per_page=100",
                       ".[] | {number, title, draft, sha: .head.sha, labels: [.labels[].name]}"):
        pr = json.loads(line)
        checks: dict[str, str] = {}
        for row in gh_api(f"repos/{repo}/commits/{pr['sha']}/check-runs?per_page=100",
                          ".check_runs[] | {name, status, conclusion, app: .app.slug,"
                          " suite: .check_suite.id}"):
            run = json.loads(row)
            if run["name"] == GATE:
                runs = [json.loads(r) for r in gh_api(
                    f"repos/{repo}/actions/runs?check_suite_id={int(run['suite'])}",
                    ".workflow_runs[] | {path, event, prs: [.pull_requests[] |"
                    " {number, base: .base.ref}]}")]
                if not trusted_gate(run["app"], runs, pr["number"], default_branch):
                    checks[GATE] = "untrusted"
                    continue
                if checks.get(GATE) == "untrusted":
                    continue
            # The API returns the latest run of each check (filter=latest), but two
            # workflows can use one job name; then a failure in either counts.
            state = run["conclusion"] if run["status"] == "completed" else "pending"
            if checks.get(run["name"]) not in (None, "success", "skipped", "neutral"):
                continue
            checks[run["name"]] = state or "pending"
        pr["checks"] = checks
        prs.append(pr)
    return prs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", required=True)
    ap.add_argument("--post", type=int, metavar="ISSUE",
                    help="comment on this issue number instead of only printing")
    args = ap.parse_args(argv)
    try:
        body = render(collect(args.repo), datetime.now(timezone.utc))
    except RuntimeError as err:
        print(f"digest: {err}", file=sys.stderr)
        return 1
    print(body)
    if args.post:
        out = subprocess.run(["gh", "issue", "comment", str(args.post), "--repo", args.repo,
                              "--body-file", "-"], input=body, capture_output=True, text=True)
        if out.returncode != 0:
            print(f"digest: posting failed: {out.stderr.strip()[:200]}", file=sys.stderr)
            return 1
        print(out.stdout.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
