"""The runner of the chapter gates (issue #11): every gate runs, and none is silent."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CHECKS = REPO / "scripts" / "checks"


def test_the_runner_reports_every_gate_on_the_real_book():
    result = subprocess.run([sys.executable, str(CHECKS / "run_all.py")], capture_output=True,
                            text=True, cwd=REPO)
    assert result.returncode == 0, result.stdout + result.stderr
    for gate_name in ("style", "prose_numbers", "references", "notebooks", "source_notes",
                      "text_overlap", "data_notes", "quizzes", "slides", "apps"):
        assert f"--- {gate_name}.py" in result.stdout


def test_the_runner_refuses_an_unknown_option():
    result = subprocess.run([sys.executable, str(CHECKS / "run_all.py"), "--submission"],
                            capture_output=True, text=True, cwd=REPO)
    assert result.returncode == 2
