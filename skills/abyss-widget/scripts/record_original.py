#!/usr/bin/env python3
"""Record the original's run on one Case, in a scratch copy of its own.

    python3 record_original.py <case-folder> [--original DIR] [--venv DIR] -- <command ...>

The case folder is port/cases/<case>/, holding a case.json as run_local.py reads
it. The script makes a fresh scratch folder, port/original-run/scratch/<case>/,
copies into its run/ the original's folder when --original names it (without
virtualenvs, port/ and the junk run_local.py leaves out), then the Case's input
files at the paths case.json gives them, and runs the command there with the
original's virtualenv first on PATH. It writes what the command printed
(standard output and standard error) to the Case's original/log.txt, and copies
each file the run made or changed into original/, keeping its path. A command
that fails is recorded too, with its exit status printed.

It writes nothing anywhere else and deletes nothing outside its scratch folder.
When original/ already holds log.txt or a file the run made, it stops and
writes nothing: a recording, EXPECTED.md or shipped/ is never overwritten.

Options:
    --original DIR  the original's folder, copied into the scratch folder first
    --venv DIR      the original's virtualenv (default: port/original-run/.venv)

Standard library only; Python 3.9+.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from run_local import JUNK_NAMES

MARKER = ".record_original"


class Stop(Exception):
    """The recording would write where it must not, or lacks what it needs."""


def left_out(path: Path, skipped: set[Path]) -> bool:
    if path.name in JUNK_NAMES or path.name.endswith(".egg-info"):
        return True
    if path.is_dir() and ((path / "pyvenv.cfg").exists() or (path / "conda-meta").is_dir()):
        return True
    return path.resolve() in skipped


def copy_original(original: Path, dest: Path, skipped: set[Path]) -> None:
    for dirpath, dirnames, filenames in os.walk(original):
        here = Path(dirpath)
        dirnames[:] = [d for d in dirnames if not left_out(here / d, skipped)]
        for name in filenames:
            src = here / name
            if left_out(src, skipped):
                continue
            target = dest / src.relative_to(original)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)


def input_files(value) -> list[str]:
    """The paths of every {"file": ...} in a Case's input."""
    if isinstance(value, dict):
        if isinstance(value.get("file"), str):
            return [value["file"]]
        return [path for item in value.values() for path in input_files(item)]
    if isinstance(value, list):
        return [path for item in value for path in input_files(item)]
    return []


def fingerprints(root: Path) -> dict[str, str]:
    prints = {}
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath)
        dirnames[:] = [d for d in dirnames if d not in JUNK_NAMES]
        for name in filenames:
            if name in JUNK_NAMES:
                continue
            path = here / name
            digest = hashlib.sha256()
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    digest.update(chunk)
            prints[path.relative_to(root).as_posix()] = digest.hexdigest()
    return prints


def taken(original: Path, rel: str) -> bool:
    """Whether writing original/<rel> would overwrite something already there."""
    target = original / rel
    if target.exists():
        return True
    return any((original / parent).is_file() for parent in Path(rel).parents if parent != Path("."))


def bin_dir(venv: Path) -> Path:
    for name in ("bin", "Scripts"):
        if (venv / name).is_dir():
            return venv / name
    raise Stop(f"no virtualenv at {venv}: make it with the original's requirements, or name one with --venv")


def record(case: Path, command: list[str], original: Path | None, venv: Path | None) -> str:
    if case.parent.name != "cases" or not (case / "case.json").is_file():
        raise Stop(f"{case} is not a Case folder: it needs a case.json and to sit in port/cases/")
    port = case.parent.parent
    venv = (venv or port / "original-run" / ".venv").resolve()
    path_dir = bin_dir(venv)
    if original and not original.is_dir():
        raise Stop(f"{original} is not a folder: --original names the original's folder")
    recorded = case / "original"
    if taken(recorded, "log.txt"):
        raise Stop(f"{recorded / 'log.txt'} is already there; nothing was run or written")

    spec = json.loads((case / "case.json").read_text(encoding="utf-8"))
    inputs = []
    for rel in input_files(spec.get("input", {})):
        src = (case / rel).resolve()
        if not src.is_relative_to(case.resolve()):
            raise Stop(f"{rel} is not inside the Case folder")
        if not src.is_file():
            raise Stop(f"{src} does not exist")
        inputs.append((src, src.relative_to(case.resolve())))

    scratch_root = port / "original-run" / "scratch"
    scratch = scratch_root / case.name
    if scratch.exists():
        if not (scratch / MARKER).is_file():
            raise Stop(f"{scratch} exists and is not a scratch folder of this script; move it away")
        shutil.rmtree(scratch)
    run_dir = scratch / "run"
    run_dir.mkdir(parents=True)
    (scratch / MARKER).write_text("made by record_original.py; deleted by its next run on this Case\n", encoding="utf-8")

    if original:
        copy_original(original.resolve(), run_dir, {port.resolve(), scratch_root.resolve(), venv})
    for src, rel in inputs:
        (run_dir / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, run_dir / rel)
    before = fingerprints(run_dir)

    env = dict(os.environ)
    env.pop("PYTHONHOME", None)
    env["VIRTUAL_ENV"] = str(venv)
    env["PATH"] = os.pathsep.join([str(path_dir), env.get("PATH", "")])
    log_path = scratch / "log.txt"
    with open(log_path, "wb") as log:
        try:
            code = subprocess.run(command, cwd=run_dir, env=env, stdout=log, stderr=subprocess.STDOUT).returncode
        except OSError as error:
            log.write(f"{error}\n".encode())
            code = 127

    made = sorted(rel for rel, digest in fingerprints(run_dir).items() if before.get(rel) != digest)
    clashes = [rel for rel in made if rel == "log.txt" or taken(recorded, rel)]
    if clashes:
        raise Stop(f"{', '.join(clashes)} would overwrite the log or a file already in {recorded}; "
                   f"nothing was written (the run is in {scratch})")

    recorded.mkdir(exist_ok=True)
    shutil.copy2(log_path, recorded / "log.txt")
    for rel in made:
        (recorded / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(run_dir / rel, recorded / rel)
    return f"{case.name}: the command exited with {code}; recorded log.txt and {len(made)} file(s) in {recorded}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("case", type=Path)
    parser.add_argument("--original", type=Path)
    parser.add_argument("--venv", type=Path)
    argv = sys.argv[1:]
    if "--" not in argv or argv.index("--") == len(argv) - 1:
        parser.error("give the command after --")
    args = parser.parse_args(argv[:argv.index("--")])
    command = argv[argv.index("--") + 1:]
    try:
        print(record(args.case.resolve(), command, args.original, args.venv))
    except Stop as stop:
        print(f"{args.case.name}: stopped: {stop}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
