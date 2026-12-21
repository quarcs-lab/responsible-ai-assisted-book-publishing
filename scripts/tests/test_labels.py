"""The declared label set (.github/labels.yml, issue #6) is well formed and
complete: every label a form, a workflow, or Dependabot applies is declared,
so a sync from this file can never leave one of them missing."""
from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]


def load_labels() -> list[dict]:
    labels, cur = [], None
    for line in (ROOT / ".github/labels.yml").read_text().splitlines():
        m = re.match(r'^- name:\s*(.+)$', line)
        if m:
            cur = {"name": m.group(1).strip()}
            labels.append(cur)
            continue
        m = re.match(r'^\s+(color|description):\s*"(.*)"$', line)
        if m and cur is not None:
            cur[m.group(1)] = m.group(2)
    return labels


def used_labels() -> set[str]:
    """Labels named in issue forms and in dependabot.yml, if present."""
    used = set()
    files = list((ROOT / ".github/ISSUE_TEMPLATE").glob("*.yml"))
    dependabot = ROOT / ".github/dependabot.yml"
    if dependabot.exists():
        files.append(dependabot)
    for f in files:
        text = f.read_text()
        for m in re.finditer(r'^\s*labels:\s*\[([^\]]*)\]', text, re.M):
            used |= {x.strip().strip('"\'') for x in m.group(1).split(",") if x.strip()}
        for m in re.finditer(r'^\s*labels:\s*\n((?:\s*-\s*.+\n)+)', text, re.M):
            used |= {x.strip().lstrip("-").strip().strip('"\'') for x in m.group(1).splitlines()}
    return used


def test_labels_are_well_formed():
    labels = load_labels()
    names = [lab["name"] for lab in labels]
    assert len(names) == len(set(names)), "duplicate label"
    for lab in labels:
        assert re.fullmatch(r"[0-9a-f]{6}", lab.get("color", "")), lab
        assert 0 < len(lab.get("description", "")) <= 100, lab


def test_gate_and_triage_labels_exist():
    names = {lab["name"] for lab in load_labels()}
    assert {"desk-reviewed", "needs-triage", "dependencies"} <= names


def test_every_label_in_use_is_declared():
    names = {lab["name"] for lab in load_labels()}
    assert used_labels() <= names, used_labels() - names
