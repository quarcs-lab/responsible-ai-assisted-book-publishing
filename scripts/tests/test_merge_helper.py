"""The merge helper never opens a pager, and the setting stays inside it.

`gh` sends its output to a pager whenever standard output is a terminal, and
`mergepr` is meant to run in one. A pager waiting at `(END)` hid the
confirmation prompt from the owner on 19 December (issue #56), so the helper
sets `GH_PAGER=cat` once, before its first `gh` call. It sets it with
`local -x`, because in zsh `typeset -x` and `export` inside a function leave
the variable set in the shell of the owner after the function returns.

The helper itself cannot run here: it needs a terminal to confirm at and
refuses inside Claude Code. These tests read the script instead, and the last
one runs the exact line in zsh to show what its scope is. The owner confirms
the rest on the next merge, which should reach the prompt with no `(END)`.
"""
from __future__ import annotations

import pathlib
import re
import shutil
import subprocess

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
HELPER = REPO / "scripts" / "admin" / "mergepr.zsh"

PAGER_LINE = "local -x GH_PAGER=cat"
GH_CALL = re.compile(r"(?:^|[\s($;|&`])gh\s+[a-z]")


def body(text: str) -> list[str]:
    """The lines of the mergepr function, without its comment lines."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("mergepr() {"))
    end = next(i for i in range(start + 1, len(lines)) if lines[i] == "}")
    return [line for line in lines[start + 1:end] if not line.lstrip().startswith("#")]


def pager_problems(text: str) -> list[str]:
    """What keeps a script from meeting issue #56; empty when it meets it."""
    problems = []
    code = body(text)
    sets = [i for i, line in enumerate(code) if line.strip() == PAGER_LINE]
    calls = [i for i, line in enumerate(code) if GH_CALL.search(line)]
    others = [line.strip() for line in text.splitlines()
              if "GH_PAGER" in line and not line.lstrip().startswith("#")
              and line.strip() != PAGER_LINE]
    if len(sets) != 1:
        problems.append(f"the function holds {len(sets)} lines `{PAGER_LINE}`, not one")
    if not calls:
        problems.append("the function calls gh nowhere, so the test reads the wrong text")
    elif sets and sets[0] > calls[0]:
        problems.append(f"gh runs before GH_PAGER is set: {code[calls[0]].strip()}")
    if others:
        problems.append(f"GH_PAGER is set another way as well: {others}")
    return problems


def helper(*lines: str) -> str:
    return "\n".join(["mergepr() {", *lines, "}", ""])


def test_the_helper_sets_gh_pager_once_before_its_first_gh_call():
    assert pager_problems(HELPER.read_text()) == []


@pytest.mark.parametrize("text, message", [
    (helper('  repo=$(gh repo view --json nameWithOwner)'), "not one"),
    (helper('  repo=$(gh repo view --json nameWithOwner)', f"  {PAGER_LINE}"), "before GH_PAGER"),
    (helper(f"  {PAGER_LINE}", f"  {PAGER_LINE}", "  gh pr view 5"), "not one"),
    (helper("  typeset -x GH_PAGER=cat", "  gh pr view 5"), "another way"),
    (helper("  export GH_PAGER=cat", f"  {PAGER_LINE}", "  gh pr view 5"), "another way"),
    (helper(f"  {PAGER_LINE}", "  echo done"), "calls gh nowhere"),
])
def test_the_check_catches_each_way_of_missing_it(text, message):
    assert any(message in problem for problem in pager_problems(text))


def test_the_install_note_still_says_to_copy_it_again():
    assert "Copy it again after a template upgrade changes it." in HELPER.read_text()


@pytest.mark.skipif(shutil.which("zsh") is None, reason="zsh not available")
def test_the_line_reaches_gh_and_leaves_the_shell_unchanged():
    script = (
        "unset GH_PAGER\n"
        f"probe() {{ {PAGER_LINE}; print -r -- \"inside=$(printenv GH_PAGER)\"; }}\n"
        "probe\n"
        'print -r -- "after=${GH_PAGER-unset}"\n'
    )
    out = subprocess.run(["zsh", "-f", "-c", script], capture_output=True, text=True,
                         check=True).stdout.split()
    assert out == ["inside=cat", "after=unset"]
