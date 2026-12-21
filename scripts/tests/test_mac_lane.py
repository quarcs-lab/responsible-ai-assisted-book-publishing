"""The Mac lane: a launchd agent that keeps Remote Control alive (issue #9).

The scripts must never install anything by themselves, so the tests run them
only with --dry-run, under a throwaway HOME, and check that they printed the
launchd commands, produced an agent file that plutil accepts, and wrote
nothing. The macOS-only parts are skipped elsewhere.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MAC = ROOT / "scripts" / "mac"
SCRIPTS = ["install.sh", "uninstall.sh", "rc-keepalive.sh"]
on_mac = pytest.mark.skipif(
    sys.platform != "darwin" or shutil.which("plutil") is None, reason="macOS only")


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash not available")
@pytest.mark.parametrize("name", SCRIPTS)
def test_script_parses(name):
    result = subprocess.run(["bash", "-n", str(MAC / name)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def dry_run(script, home):
    env = {**os.environ, "HOME": str(home)}
    return subprocess.run(["bash", str(MAC / script), "--dry-run"], capture_output=True,
                          text=True, env=env, timeout=60)


@on_mac
def test_install_dry_run_prints_the_commands_and_writes_nothing(tmp_path):
    result = dry_run("install.sh", tmp_path)
    assert result.returncode == 0, result.stderr
    out = result.stdout
    assert ": OK" in out                                  # plutil -lint on the agent file
    assert "+ launchctl bootstrap gui/" in out
    assert "<string>/usr/bin/caffeinate</string>" in out  # keeps the Mac awake
    assert "rc-keepalive-" in out and "Application\\ Support" in out  # a copy, outside the repo
    assert list(tmp_path.iterdir()) == []                 # nothing written under HOME


@on_mac
def test_uninstall_dry_run_prints_the_commands_and_removes_nothing(tmp_path):
    result = dry_run("uninstall.sh", tmp_path)
    assert result.returncode == 0, result.stderr
    assert "+ launchctl bootout gui/" in result.stdout
    assert "Dry run: nothing was removed." in result.stdout
    assert list(tmp_path.iterdir()) == []


def test_launchd_runs_a_copy_not_the_file_in_the_repository():
    """An agent that edits scripts/mac/rc-keepalive.sh must not change what
    launchd runs at the next login; only a new install does."""
    text = (MAC / "install.sh").read_text()
    assert 'install -m 0755 "$HERE/rc-keepalive.sh" "$KEEPALIVE"' in text
    assert '<string>$(xml "$KEEPALIVE")</string>' in text
