"""The daily status digest (issue #10): the comment it renders, and how it makes
titles written by other people inert before posting them."""
import importlib.util
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("digest", ROOT / "scripts" / "status" / "digest.py")
D = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(D)

NOW = datetime(2026, 12, 17, 6, 0, tzinfo=timezone.utc)


def pr(number, checks, labels=(), title="A title", draft=False):
    return {"number": number, "title": title, "draft": draft, "labels": list(labels),
            "checks": dict(checks)}


def test_titles_cannot_mention_link_or_break_the_table():
    out = D.inert("ping @owner [click](https://x.y) <img src=x> a|b `code` **bold**\nline2")
    assert "@owner" not in out and "@\u200bowner" in out
    # Every ASCII mark but @ is escaped: drop each backslash pair, and none is left.
    bare = re.sub(r"\\.", "", out)
    assert all(c.isalnum() or c in " @\u200b" or not c.isascii() for c in bare), bare
    assert "\n" not in out


def test_bare_urls_and_www_cannot_autolink():
    out = D.inert("see https://evil.example and WWW.evil.example and ftp://x")
    for raw in ["https://", "WWW.", "ftp://"]:
        assert raw not in out, raw


def test_html_entities_stay_literal():
    """&commat;owner would otherwise decode to a mention (a named entity; the
    numeric &#64; was already broken by escaping #), &colon; to a colon."""
    out = D.inert("hi &commat;owner &#64;x https&colon;//x &amp;")
    assert "&" not in re.sub(r"\\&", "", out)


def test_control_and_invisible_characters_are_dropped():
    out = D.inert("ab\u202eRTL\u200bzw\x07bell")
    assert "\u202e" not in out and "\x07" not in out and "\u200b" not in out


def test_only_the_real_gate_is_trusted():
    real = {"path": ".github/workflows/risk-gate.yml", "event": "pull_request_target",
            "prs": [{"number": 7, "base": "main"}]}
    assert D.trusted_gate("github-actions", [real], 7, "main")
    assert not D.trusted_gate("some-app", [real], 7, "main")
    assert not D.trusted_gate("github-actions", [{**real, "event": "pull_request"}], 7, "main")
    assert not D.trusted_gate("github-actions", [{**real, "path": ".github/workflows/x.yml"}], 7, "main")
    assert not D.trusted_gate("github-actions", [{**real, "prs": [{"number": 7, "base": "x"}]}], 7, "main")
    assert not D.trusted_gate("github-actions", [{**real, "prs": [{"number": 8, "base": "main"}]}], 7, "main")
    assert not D.trusted_gate("github-actions", [], 7, "main")


def test_a_forged_gate_reads_as_high():
    assert D.risk({"risk-gate": "untrusted"}, []).startswith("HIGH")


def test_check_names_are_made_inert_too():
    """A pull request names checks through its own workflows."""
    body = D.render([pr(5, {"@owner [x](https://e.x)": "failure", "risk-gate": "failure"})], NOW)
    row = next(line for line in body.splitlines() if line.startswith("| #5"))
    assert "@owner" not in row and "https://" not in row and "[x]" not in row


def test_long_titles_are_cut():
    assert len(D.inert("x" * 500)) == D.MAX_TITLE


def test_risk_class_follows_the_gate_and_the_label():
    assert D.risk({}, []) == "not classified yet"
    assert D.risk({"risk-gate": "pending"}, []) == "being classified"
    assert D.risk({"risk-gate": "success"}, []) == "LOW"
    assert D.risk({"risk-gate": "success"}, ["desk-reviewed"]) == "HIGH, desk-reviewed"
    assert D.risk({"risk-gate": "failure"}, []) == "HIGH, waiting for a desk review"


def test_render_lists_failing_and_running_checks_but_not_the_gate_itself():
    body = D.render([pr(7, {"risk-gate": "failure", "tests": "failure", "build": "pending",
                            "checks": "success"}),
                     pr(3, {"risk-gate": "success", "tests": "success"}, draft=True)], NOW)
    rows = [line for line in body.splitlines() if line.startswith("| #")]
    assert rows[0].startswith("| #3 (draft) |") and "| LOW |" in rows[0]
    assert "| tests | build |" in rows[1] and "risk-gate" not in rows[1]
    assert "2 open, 1 low risk, 1 failing checks." in body


def test_render_with_nothing_open():
    assert "No open pull requests." in D.render([], NOW)
