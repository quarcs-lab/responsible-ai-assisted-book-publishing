"""The cloud setup script and the SessionStart hook (issue #8, lane 2).

The setup script is pasted into the cloud environment's settings, so it cannot
read .python-version and carries the version itself. These tests keep the two
in step and check that both scripts parse. The scripts themselves run on a
fresh Ubuntu VM in .github/workflows/cloud-setup.yml.
"""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SETUP = ROOT / "scripts" / "cloud" / "setup.sh"
HOOK = ROOT / ".claude" / "hooks" / "session-start.sh"


def test_setup_script_pins_the_same_python_as_the_project():
    pinned = (ROOT / ".python-version").read_text().strip()
    found = re.findall(r"^PYTHON_VERSION=(\S+)$", SETUP.read_text(), re.M)
    assert found == [pinned], f"scripts/cloud/setup.sh pins {found}, .python-version says {pinned}"


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash not available")
@pytest.mark.parametrize("script", [SETUP, HOOK], ids=["setup.sh", "session-start.sh"])
def test_script_parses(script):
    result = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_setup_script_never_fails_the_session():
    """Every exit path exits 0, as the cloud documentation asks."""
    exits = re.findall(r"^\s*exit\s+(\S+)", SETUP.read_text(), re.M)
    assert exits and set(exits) == {"0"}
