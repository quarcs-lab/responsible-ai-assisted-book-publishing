"""Compare a ruleset read from the GitHub API with the file that defines it.

    gh api repos/OWNER/NAME/rulesets/ID | python3 -I ruleset_diff.py .github/rulesets/main.json

Prints "same", or "differs: " and the fields that differ. Fields GitHub adds on
its own (ids, dates, links, and rule parameters the file leaves out) are not
compared, so a ruleset matches when every field the file sets has its value.
"""
from __future__ import annotations

import json
import sys


def checks(rule: dict) -> list[tuple[str, int | None]]:
    return sorted((c["context"], c.get("integration_id"))
                  for c in rule.get("parameters", {}).get("required_status_checks", []))


def differences(live: dict, want: dict) -> list[str]:
    found = [key for key in ("name", "target", "enforcement", "conditions")
             if live.get(key) != want[key]]
    if (live.get("bypass_actors") or []) != want["bypass_actors"]:
        found.append("bypass_actors")
    live_rules = {rule["type"]: rule for rule in live.get("rules", [])}
    for rule in want["rules"]:
        got = live_rules.get(rule["type"])
        if got is None:
            found.append(f"rule {rule['type']} missing")
            continue
        for key, value in rule.get("parameters", {}).items():
            if key == "required_status_checks":
                if checks(got) != checks(rule):
                    found.append("required checks")
            elif got.get("parameters", {}).get(key) != value:
                found.append(f"{rule['type']}.{key}")
    extra = sorted(set(live_rules) - {rule["type"] for rule in want["rules"]})
    if extra:
        found.append("extra rules " + ", ".join(extra))
    return found


def main() -> int:
    with open(sys.argv[1], encoding="utf-8") as fh:
        want = json.load(fh)
    found = differences(json.load(sys.stdin), want)
    print("same" if not found else "differs: " + "; ".join(found))
    return 0


if __name__ == "__main__":
    sys.exit(main())
