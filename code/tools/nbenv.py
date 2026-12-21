"""The notebook environment: the Python and packages Google Colab ships (issue #7).

A reader opens a chapter notebook in Colab and presses Run all. The outputs the
book saves in that notebook should be what Colab prints, so the notebooks
execute locally in `.venv-nb/`, an environment pinned to the versions of the
Colab runtime. The tooling environment (`.venv/`, Python 3.14) never runs a
notebook cell.

    .venv/bin/python code/tools/nbenv.py check             # pins, lock, constraints and a built env agree; no network
    .venv/bin/python code/tools/nbenv.py build [--force]   # create .venv-nb/ from the lock and register its kernel
    .venv/bin/python code/tools/nbenv.py build --dry-run   # print the commands, change nothing
    .venv/bin/python code/tools/nbenv.py pin               # re-pin requirements-notebook.in from the recorded Colab commit; no network
    .venv/bin/python code/tools/nbenv.py pin --latest      # fetch the newest Colab package list, re-pin, re-lock
    .venv/bin/python code/tools/nbenv.py pin --commit SHA  # the same for one commit of that list
    .venv/bin/python code/tools/nbenv.py probe             # print a cell to run in Colab
    .venv/bin/python code/tools/nbenv.py compare < out.json  # compare its output with the pins

WHERE THE VERSIONS COME FROM. Google publishes the packages of the Colab runtime
in https://github.com/googlecolab/backend-info (pip-freeze.txt, os-info.txt).
`pin` reads one commit of it and writes three files:

  env/colab.json               the source, the commit and its date, the Colab
                               Python, and the Colab version of every direct
                               notebook package
  env/colab-constraints.txt    every plain name==version line of the Colab
                               freeze, so the packages the notebook packages
                               pull in resolve to Colab versions too
  requirements-notebook.in     the direct packages, each pinned to its Colab
                               version (the names are yours; the versions are
                               rewritten)

and then compiles requirements-notebook.txt, the hash lock every build reads.
To add a package, add a line `name==0` to requirements-notebook.in and run
`pin`; it takes the version from the recorded commit without the network.

THE LIST IS A RECORD, NOT THE LIVE RUNTIME. backend-info says so itself: it
reflects the last run of the script that generates it. `probe` prints a cell to
run in a fresh Colab notebook, and `compare` reads what it printed, so a human
can confirm the pins against the runtime a reader actually gets.

THE KERNEL STAYS INSIDE .venv-nb/. `build` registers the kernel with
`--prefix .venv-nb`, never in the home folder, and `kernel_env()` gives the
environment variables that let a notebook runner find it. Deleting .venv-nb/
removes every trace of it.

The Python of .venv-nb/ matches Colab to the minor version (3.13). The patch
release is whatever uv provides, which `check` reports but does not fail on:
a patch release does not change what a notebook prints.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COLAB_JSON = Path("env/colab.json")
CONSTRAINTS = Path("env/colab-constraints.txt")
REQ_IN = Path("requirements-notebook.in")
LOCK = Path("requirements-notebook.txt")
VENV = Path(".venv-nb")
STAMP = VENV / ".lock.sha256"
KERNEL = "book-colab"
KERNEL_DISPLAY = "Python (Colab pins)"

SOURCE_REPO = "googlecolab/backend-info"
SOURCE_URL = f"https://github.com/{SOURCE_REPO}"
RAW = "https://raw.githubusercontent.com/" + SOURCE_REPO + "/{sha}/{name}"
API_COMMITS = "https://api.github.com/repos/" + SOURCE_REPO + "/commits"
USER_AGENT = "book-template-nbenv"

NAME = r"[A-Za-z0-9][A-Za-z0-9._-]*"
FREEZE_LINE = re.compile(rf"({NAME})==([0-9A-Za-z.!]+)")
PIN_LINE = re.compile(rf"^(\s*)({NAME})(\s*==\s*)(\S+)(.*)$")
LOCK_LINE = re.compile(rf"^({NAME})==([^\s;\\]+)")
PYTHON_LINE = re.compile(r"^Python (\d+\.\d+\.\d+)\s*$", re.M)
SHA = re.compile(r"[0-9a-f]{40}")


def norm(name: str) -> str:
    """The normalized form of a package name (PEP 503)."""
    return re.sub(r"[-_.]+", "-", name).lower()


def minor(version: str) -> str:
    return ".".join(version.split(".")[:2])


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- #
# Parsing: pure functions over text, so the tests need no network and no files
# --------------------------------------------------------------------------- #
def parse_freeze(text: str) -> dict[str, tuple[str, str]]:
    """{normalized name: (name, version)} for every plain `name==version` line.
    A line with a local version label (`+cu126`), a URL, or a marker is left
    out: such a build does not exist on PyPI for every platform."""
    out = {}
    for line in text.splitlines():
        m = FREEZE_LINE.fullmatch(line.strip())
        if m:
            out[norm(m.group(1))] = (m.group(1), m.group(2))
    return out


def parse_python(os_info: str) -> str:
    m = PYTHON_LINE.search(os_info)
    if not m:
        raise ValueError("os-info.txt names no `Python X.Y.Z` line")
    return m.group(1)


def read_pins(text: str) -> dict[str, tuple[str, str]]:
    """{normalized name: (name, version)} for each `name==version` line of a
    requirements .in file; comments and blank lines are skipped."""
    out = {}
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        m = PIN_LINE.match(line)
        if m:
            out[norm(m.group(2))] = (m.group(2), m.group(4))
    return out


def rewrite_pins(text: str, colab: dict[str, tuple[str, str]]) -> tuple[str, list[str], list[str]]:
    """Set every pin of a requirements .in to its Colab version. Returns the new
    text, the changes made, and the packages Colab does not ship."""
    lines, changes, missing = [], [], []
    for line in text.splitlines():
        m = None if line.lstrip().startswith("#") else PIN_LINE.match(line)
        if m:
            key = norm(m.group(2))
            if key not in colab:
                missing.append(m.group(2))
            else:
                new = colab[key][1]
                if new != m.group(4):
                    changes.append(f"{m.group(2)} {m.group(4)} -> {new}")
                line = f"{m.group(1)}{m.group(2)}{m.group(3)}{new}{m.group(5)}"
        lines.append(line)
    return "\n".join(lines) + "\n", changes, missing


def read_lock(text: str) -> dict[str, set[str]]:
    """{normalized name: {versions}} from a compiled lock. A universal lock can
    list one package twice, under different markers."""
    out: dict[str, set[str]] = {}
    for line in text.splitlines():
        m = LOCK_LINE.match(line)
        if m:
            out.setdefault(norm(m.group(1)), set()).add(m.group(2))
    return out


def constraints_text(freeze: dict[str, tuple[str, str]], sha: str, date: str) -> str:
    head = [
        "# The packages of the Google Colab runtime, as plain name==version pins.",
        "# GENERATED by `code/tools/nbenv.py pin`; never edit it by hand.",
        f"# Source: {SOURCE_URL}, pip-freeze.txt at",
        f"# commit {sha} ({date}).",
        "# Lines with a local version label (+cu126) or a URL are left out: those",
        "# builds are not on PyPI for every platform.",
    ]
    body = [f"{name}=={version}" for _, (name, version) in sorted(freeze.items())]
    return "\n".join(head + body) + "\n"


def compile_command(python: str) -> list[str]:
    return ["uv", "pip", "compile", str(REQ_IN), "--constraint", str(CONSTRAINTS),
            "--universal", "--generate-hashes", "--python-version", minor(python),
            "--output-file", str(LOCK), "--quiet"]


# --------------------------------------------------------------------------- #
# check: do the four files, and a built environment, agree?
# --------------------------------------------------------------------------- #
def load_colab(root: Path) -> dict:
    data = json.loads((root / COLAB_JSON).read_text())
    for key in ("source", "commit", "date", "python", "packages"):
        if key not in data:
            raise ValueError(f"{COLAB_JSON}: missing key {key!r}")
    return data


def check_files(root: Path) -> list[str]:
    """Problems among env/colab.json, the constraints, the .in and the lock."""
    problems: list[str] = []
    try:
        colab = load_colab(root)
    except (OSError, ValueError) as exc:
        return [f"{COLAB_JSON}: cannot be read ({exc})"]
    if not SHA.fullmatch(str(colab["commit"])):
        problems.append(f"{COLAB_JSON}: commit {colab['commit']!r} is not a full commit SHA")
    try:
        constraints = (root / CONSTRAINTS).read_text()
        pins = read_pins((root / REQ_IN).read_text())
        lock_text = (root / LOCK).read_text()
    except OSError as exc:
        return problems + [f"cannot read {exc.filename}"]
    if f"commit {colab['commit']}" not in constraints:
        problems.append(f"{CONSTRAINTS} was not written from commit {colab['commit']} "
                        f"named in {COLAB_JSON}; run `nbenv.py pin`")
    freeze = parse_freeze(constraints)
    recorded = {norm(k): (k, v) for k, v in colab["packages"].items()}
    if set(recorded) != set(pins):
        problems.append(f"{COLAB_JSON} and {REQ_IN} list different packages; run `nbenv.py pin`")
    for key, (name, version) in sorted(pins.items()):
        if key not in freeze:
            problems.append(f"{REQ_IN}: {name} is not in the Colab runtime")
        elif freeze[key][1] != version:
            problems.append(f"{REQ_IN}: {name}=={version}, but Colab ships {freeze[key][1]}; "
                            "run `nbenv.py pin`")
        if key in recorded and recorded[key][1] != version:
            problems.append(f"{COLAB_JSON}: {name} is {recorded[key][1]}, "
                            f"but {REQ_IN} pins {version}")
    if f"--python-version {minor(colab['python'])}" not in lock_text:
        problems.append(f"{LOCK} was not compiled for Python {minor(colab['python'])}; "
                        "run `nbenv.py pin`")
    if f"--constraint {CONSTRAINTS}" not in lock_text:
        problems.append(f"{LOCK} was not compiled against {CONSTRAINTS}; run `nbenv.py pin`")
    lock = read_lock(lock_text)
    for key, (name, version) in sorted(pins.items()):
        if lock.get(key) != {version}:
            found = ", ".join(sorted(lock.get(key, set()))) or "nothing"
            problems.append(f"{LOCK}: {name} is locked at {found}, but {REQ_IN} pins {version}; "
                            "run `nbenv.py pin`")
    return problems


def installed(root: Path, names: list[str]) -> dict:
    """The Python and package versions inside .venv-nb/, read by its own interpreter."""
    code = ("import importlib.metadata as m, json, platform, sys\n"
            "out = {'python': platform.python_version(), 'packages': {}}\n"
            "for n in sys.argv[1:]:\n"
            "    try: out['packages'][n] = m.version(n)\n"
            "    except m.PackageNotFoundError: out['packages'][n] = None\n"
            "print(json.dumps(out))")
    r = subprocess.run([str(root / VENV / "bin" / "python"), "-I", "-c", code, *names],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def check_venv(root: Path) -> tuple[list[str], list[str]]:
    """(problems, notes) for a built .venv-nb/; an unbuilt one is a note only."""
    if not (root / VENV / "bin" / "python").exists():
        return [], [f"{VENV}/ is not built here (run `nbenv.py build` before executing a notebook)"]
    problems, notes = [], []
    if not (root / STAMP).exists() or (root / STAMP).read_text().strip() != sha256(root / LOCK):
        problems.append(f"{VENV}/ was built from another {LOCK}; run `nbenv.py build`")
    colab = load_colab(root)
    pins = read_pins((root / REQ_IN).read_text())
    got = installed(root, [name for name, _ in pins.values()])
    if minor(got["python"]) != minor(colab["python"]):
        problems.append(f"{VENV}/ runs Python {got['python']}, Colab runs {colab['python']}")
    elif got["python"] != colab["python"]:
        notes.append(f"{VENV}/ runs Python {got['python']}; Colab runs {colab['python']} "
                     "(same minor version, which is what is pinned)")
    for name, version in pins.values():
        have = got["packages"].get(name)
        if have != version:
            problems.append(f"{VENV}/: {name} is {have or 'not installed'}, the pin is {version}")
    spec = root / VENV / "share" / "jupyter" / "kernels" / KERNEL / "kernel.json"
    if not spec.exists():
        problems.append(f"{VENV}/ has no registered kernel {KERNEL!r}; run `nbenv.py build`")
    else:
        argv0 = json.loads(spec.read_text())["argv"][0]
        if not Path(argv0).exists():
            problems.append(f"the kernel {KERNEL!r} points at {argv0}, which does not exist "
                            "(the folder moved?); run `nbenv.py build --force`")
    return problems, notes


def kernel_env(root: Path = ROOT, base: dict | None = None) -> dict:
    """Environment variables under which a notebook runner finds the kernel."""
    import os
    env = dict(os.environ if base is None else base)
    share = str(root / VENV / "share" / "jupyter")
    env["JUPYTER_PATH"] = share + (":" + env["JUPYTER_PATH"] if env.get("JUPYTER_PATH") else "")
    return env


# --------------------------------------------------------------------------- #
# Commands
# --------------------------------------------------------------------------- #
def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8")


def latest_commit() -> tuple[str, str]:
    data = json.loads(fetch(API_COMMITS + "?path=pip-freeze.txt&per_page=1"))
    return data[0]["sha"], data[0]["commit"]["committer"]["date"][:10]


def commit_date(sha: str) -> str:
    return json.loads(fetch(f"{API_COMMITS}/{sha}"))["commit"]["committer"]["date"][:10]


def need_uv() -> None:
    if not shutil.which("uv"):
        sys.exit("nbenv: uv is not on PATH; install it from https://docs.astral.sh/uv/")


def cmd_pin(root: Path, latest: bool, commit: str | None) -> int:
    need_uv()
    if latest or commit:
        sha, date = latest_commit() if latest else (commit, None)
        if not SHA.fullmatch(sha):
            sys.exit(f"nbenv: {sha!r} is not a full commit SHA")
        date = date or commit_date(sha)
        freeze = parse_freeze(fetch(RAW.format(sha=sha, name="pip-freeze.txt")))
        python = parse_python(fetch(RAW.format(sha=sha, name="os-info.txt")))
        (root / CONSTRAINTS).parent.mkdir(parents=True, exist_ok=True)
        (root / CONSTRAINTS).write_text(constraints_text(freeze, sha, date))
        print(f"Colab packages read from {SOURCE_REPO} at {sha[:8]} ({date}): "
              f"{len(freeze)} plain pins, Python {python}")
    else:
        colab = load_colab(root)
        sha, date, python = colab["commit"], colab["date"], colab["python"]
        freeze = parse_freeze((root / CONSTRAINTS).read_text())
        print(f"Re-pinning from the recorded commit {sha[:8]} ({date}), without the network")
    text, changes, missing = rewrite_pins((root / REQ_IN).read_text(), freeze)
    if missing:
        sys.exit(f"nbenv: Colab does not ship {', '.join(missing)}. A notebook package must be "
                 "one a reader already has in Colab; remove it from requirements-notebook.in.")
    (root / REQ_IN).write_text(text)
    pins = read_pins(text)
    colab = {"source": SOURCE_URL, "commit": sha, "date": date, "python": python,
             "packages": {name: version for name, version in sorted(pins.values())}}
    (root / COLAB_JSON).write_text(json.dumps(colab, indent=2) + "\n")
    for change in changes:
        print(f"  {change}")
    print(f"  {len(pins)} direct packages pinned; compiling {LOCK}")
    subprocess.run(compile_command(python), cwd=root, check=True)
    problems = check_files(root)
    for p in problems:
        print(f"  PROBLEM {p}")
    return 1 if problems else 0


def cmd_build(root: Path, force: bool, dry_run: bool) -> int:
    colab = load_colab(root)
    problems = check_files(root)
    if problems:
        print("nbenv: fix these before building:\n  - " + "\n  - ".join(problems), file=sys.stderr)
        return 1
    venv, python = root / VENV, root / VENV / "bin" / "python"
    if not force and python.exists() and (root / STAMP).exists() \
            and (root / STAMP).read_text().strip() == sha256(root / LOCK):
        print(f"{VENV}/ is up to date with {LOCK}.")
        return 0
    steps = [
        ["uv", "venv", str(VENV), "--python", minor(colab["python"]), "--quiet"],
        ["uv", "pip", "install", "--python", str(VENV / "bin" / "python"),
         "--require-hashes", "-r", str(LOCK), "--quiet"],
        [str(VENV / "bin" / "python"), "-Xfrozen_modules=off", "-m", "ipykernel", "install",
         "--prefix", str(VENV),
         "--name", KERNEL, "--display-name", KERNEL_DISPLAY],
    ]
    if dry_run:
        if venv.exists():
            print(f"remove {VENV}/")
        for step in steps:
            print(" ".join(step))
        return 0
    need_uv()
    if venv.exists():
        shutil.rmtree(venv)
    for step in steps:
        subprocess.run(step, cwd=root, check=True)
    # ipykernel writes the interpreter path it was started with; record the
    # absolute one, so a runner started elsewhere still finds it. Frozen
    # modules off: otherwise the debugger prints a warning at every start.
    spec = venv / "share" / "jupyter" / "kernels" / KERNEL / "kernel.json"
    data = json.loads(spec.read_text())
    data["argv"] = [str(python.absolute()), "-Xfrozen_modules=off"] + data["argv"][1:]
    spec.write_text(json.dumps(data, indent=1) + "\n")
    (root / STAMP).write_text(sha256(root / LOCK) + "\n")
    print(f"{VENV}/ built from {LOCK}; kernel {KERNEL!r} registered inside it.")
    return cmd_check(root)


def cmd_check(root: Path) -> int:
    problems = check_files(root)
    notes: list[str] = []
    if not problems:
        venv_problems, notes = check_venv(root)
        problems += venv_problems
    colab = load_colab(root) if (root / COLAB_JSON).exists() else None
    if colab:
        print(f"Colab record: {colab['commit'][:8]} ({colab['date']}), Python {colab['python']}, "
              + ", ".join(f"{k} {v}" for k, v in colab["packages"].items()))
    for n in notes:
        print(f"  note: {n}")
    if problems:
        print(f"{len(problems)} problem(s):\n  - " + "\n  - ".join(problems))
        return 1
    print("The notebook environment agrees with the Colab record.")
    return 0


def probe_cell(root: Path) -> str:
    names = [name for name, _ in read_pins((root / REQ_IN).read_text()).values()]
    return ("# Run in a fresh Colab notebook, then save the printed line to a file\n"
            "# and pass it to `nbenv.py compare`.\n"
            "import importlib.metadata as m, json, platform\n"
            f"names = {names!r}\n"
            "print(json.dumps({'python': platform.python_version(),\n"
            "                  'packages': {n: m.version(n) for n in names}}))")


def compare(colab: dict, live: dict) -> list[str]:
    diffs = []
    if live.get("python") != colab["python"]:
        diffs.append(f"Python: recorded {colab['python']}, Colab runs {live.get('python')}")
    have = {norm(k): v for k, v in live.get("packages", {}).items()}
    for name, version in colab["packages"].items():
        if have.get(norm(name)) != version:
            diffs.append(f"{name}: recorded {version}, Colab runs {have.get(norm(name))}")
    return diffs


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="nbenv.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    b = sub.add_parser("build")
    b.add_argument("--force", action="store_true")
    b.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("pin")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--latest", action="store_true")
    g.add_argument("--commit")
    sub.add_parser("probe")
    sub.add_parser("compare")
    args = ap.parse_args(argv)
    if args.cmd == "check":
        return cmd_check(ROOT)
    if args.cmd == "build":
        return cmd_build(ROOT, args.force, args.dry_run)
    if args.cmd == "pin":
        return cmd_pin(ROOT, args.latest, args.commit)
    if args.cmd == "probe":
        print(probe_cell(ROOT))
        return 0
    diffs = compare(load_colab(ROOT), json.loads(sys.stdin.read()))
    for d in diffs:
        print(d)
    print("Colab matches the record." if not diffs else f"{len(diffs)} difference(s).")
    return 1 if diffs else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
