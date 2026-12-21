"""Skip a pipeline stage whose inputs have not changed since it last succeeded.

`run_all.py` declares, for every stage, the data it reads and the files it
writes. Before running a stage it computes a key, the SHA-256 of everything the
stage depends on:

    the stage script and every module of code/ that it imports, transitively;
    each declared input (a file, or every file under a declared directory);
    the environment: .python-version, requirements.txt, the Python version, the
    machine, the name and version of every installed package, and the values
    of the variables that steer the math libraries (run_all.py's pins).

The stage is skipped only when the manifest holds the same key AND every
declared output is on disk with the content the stage last wrote. Anything else
reruns it: a changed input, an edited script or helper, a new package version, a
deleted or edited output, an output switched by `git checkout`. Because stage 02
reads what stage 01 writes, a change ripples down the pipeline by content, and a
rerun that writes identical bytes stops the ripple.

The manifest lives in data/derived/_cache/manifest.json (git-ignored). Deleting
it, or `run_all.py --force`, reruns everything. A stage is recorded only after
it exits 0, and its key is computed before it runs, so an input edited during a
run is seen by the next one. The `reproduce` job in CI always passes `--force`:
the cache can save time on a laptop, but it can never vouch for a result there.

HASHING IS MEMOISED BY (size, mtime_ns). A raw file of several gigabytes is read
again only when its size or modification time changes. A change that keeps both
exactly is the one thing this cannot see; `--force` is the answer to any doubt.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.metadata
import json
import os
import pathlib
import platform
import sys
from dataclasses import dataclass

FORMAT = 1
ENVIRONMENT_FILES = (".python-version", "requirements.txt")
# Variables that change what the numerical libraries compute, such as the math
# pins of run_all.py: the values a stage runs with are part of its key.
MATH_VARIABLES = ("NPY_", "OPENBLAS_", "OMP_", "MKL_", "PYTHONHASHSEED")
CHUNK = 1 << 20


@dataclass(frozen=True)
class Stage:
    """A pipeline stage: its script and arguments, the data it reads, the files
    it writes. A script run once per chapter is one stage per chapter, and the
    arguments are part of its name, so each chapter has its own record."""
    script: pathlib.Path
    inputs: tuple[pathlib.Path, ...] = ()
    outputs: tuple[pathlib.Path, ...] = ()
    args: tuple[str, ...] = ()

    @property
    def name(self) -> str:
        return " ".join((self.script.name, *self.args))


def local_modules(script: pathlib.Path) -> list[pathlib.Path]:
    """The script and every module beside it that it imports, transitively."""
    here, seen, todo = script.parent, {}, [script]
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen[path] = True
        for node in ast.walk(ast.parse(path.read_text(), filename=str(path))):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            else:
                continue
            for name in names:
                candidate = here / f"{name.split('.')[0]}.py"
                if candidate.is_file():
                    todo.append(candidate)
    return sorted(seen)


def environment() -> dict:
    packages = sorted(f"{d.metadata['Name']}=={d.version}".lower()
                      for d in importlib.metadata.distributions() if d.metadata["Name"])
    return {"python": sys.version, "machine": platform.machine(),
            "system": platform.system(), "packages": packages}


class Cache:
    def __init__(self, root: pathlib.Path, manifest: pathlib.Path):
        self.root, self.path = root, manifest
        try:
            data = json.loads(manifest.read_text())
            if data.get("format") != FORMAT:
                raise ValueError
        except (OSError, ValueError):
            data = {"format": FORMAT, "stages": {}, "hashes": {}}
        self.data = data
        self._env: dict | None = None
        self.variables: dict[str, str] = {}

    def use_environment(self, env: dict[str, str]) -> None:
        """Key stages by the math variables of the environment they will run in."""
        self.variables = {k: v for k, v in env.items() if k.startswith(MATH_VARIABLES)}

    # -- hashing ----------------------------------------------------------- #
    def rel(self, path: pathlib.Path) -> str:
        try:
            return path.resolve().relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return path.resolve().as_posix()

    def file_hash(self, path: pathlib.Path) -> str:
        st = path.stat()
        memo = self.data["hashes"].get(self.rel(path))
        if memo and memo["size"] == st.st_size and memo["mtime_ns"] == st.st_mtime_ns:
            return memo["sha256"]
        h = hashlib.sha256()
        with path.open("rb") as fh:
            for block in iter(lambda: fh.read(CHUNK), b""):
                h.update(block)
        self.data["hashes"][self.rel(path)] = {
            "size": st.st_size, "mtime_ns": st.st_mtime_ns, "sha256": h.hexdigest()}
        return h.hexdigest()

    def content(self, path: pathlib.Path) -> dict[str, str] | None:
        """rel path -> sha256 for a file, or for every file under a directory."""
        if path.is_file():
            return {self.rel(path): self.file_hash(path)}
        if path.is_dir():
            files = sorted(p for p in path.rglob("*") if p.is_file())
            return {self.rel(p): self.file_hash(p) for p in files}
        return None

    def key(self, stage: Stage) -> str | None:
        """The key of a stage, or None when a declared input is missing."""
        parts: dict[str, dict[str, str]] = {"code": {}, "inputs": {}, "environment": {}}
        for module in local_modules(stage.script):
            parts["code"].update(self.content(module) or {})
        for path in stage.inputs:
            found = self.content(path)
            if found is None:
                return None
            parts["inputs"][self.rel(path)] = hashlib.sha256(
                json.dumps(found, sort_keys=True).encode()).hexdigest()
        for name in ENVIRONMENT_FILES:
            parts["environment"].update(self.content(self.root / name) or {})
        if self._env is None:
            self._env = environment()
        blob = json.dumps({"format": FORMAT, "stage": stage.name, **parts,
                           "interpreter": self._env, "variables": self.variables},
                          sort_keys=True)
        return hashlib.sha256(blob.encode()).hexdigest()

    def outputs(self, stage: Stage) -> dict[str, str] | None:
        found: dict[str, str] = {}
        for path in stage.outputs:
            files = self.content(path)
            if files is None:
                return None
            found.update(files)
        return found

    # -- the decision ------------------------------------------------------ #
    def check(self, stage: Stage) -> tuple[bool, str | None, str]:
        """(up to date, key to record after a run, the reason in words)."""
        key = self.key(stage)
        if key is None:
            return False, None, "a declared input is missing"
        entry = self.data["stages"].get(stage.name)
        if entry is None:
            return False, key, "no record of an earlier run"
        if entry["key"] != key:
            return False, key, "its code, inputs or environment changed"
        if self.outputs(stage) != entry["outputs"]:
            return False, key, "an output is missing or was changed since it ran"
        return True, key, "inputs unchanged and outputs as it left them"

    def record(self, stage: Stage, key: str | None) -> None:
        """Store a successful run. Every declared output must now exist."""
        found = self.outputs(stage)
        if found is None:
            missing = [str(p) for p in stage.outputs if not p.exists()]
            raise SystemExit(f"{stage.name} exited 0 but did not write its declared "
                             f"output(s) {missing}. Fix the declaration in run_all.py.")
        if key is None:
            self.data["stages"].pop(stage.name, None)
        else:
            self.data["stages"][stage.name] = {"key": key, "outputs": found}
        self.save()

    def forget(self, stage: Stage) -> None:
        if self.data["stages"].pop(stage.name, None) is not None:
            self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=1, sort_keys=True) + "\n")
        os.replace(tmp, self.path)
