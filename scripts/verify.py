#!/usr/bin/env python3
"""Check exact payload inventory and run trusted synthetic fixtures offline."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "SHA256SUMS"


def show_error(message):
    raise SystemExit(message)


def hashfile(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inventory():
    payload = {}
    for directory, dirs, files in os.walk(ROOT, followlinks=False):
        base = Path(directory)
        if base == ROOT and ".git" in dirs:
            dirs.remove(".git")
        if any((base / d).is_symlink() for d in dirs):
            show_error("symlinked payload directory")
        for name in files:
            path = base / name
            if path.is_symlink() or not path.is_file():
                show_error("unexpected payload file type")
            if path != MANIFEST:
                rel = path.relative_to(ROOT).as_posix()
                if not re.fullmatch(r"[A-Za-z0-9_/.-]+", rel):
                    show_error("unexpected payload path")
                payload[rel] = hashfile(path)
    return dict(sorted(payload.items()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seal", action="store_true")
    parser.add_argument("--expect-manifest")
    args = parser.parse_args()
    files = inventory()
    if args.seal:
        with MANIFEST.open("x") as f:
            f.writelines(f"{sha}  {name}\n" for name, sha in files.items())
        return
    if args.expect_manifest is not None and hashfile(MANIFEST) != args.expect_manifest:
        show_error("manifest identity mismatch")
    expected = {}
    for line in MANIFEST.read_text().splitlines():
        m = re.fullmatch(r"([a-f0-9]{64})  ([A-Za-z0-9_/.-]+)", line)
        if m is None or m[2] in expected:
            show_error("malformed or repeated manifest entry")
        expected[m[2]] = m[1]
    if files != expected:
        show_error("manifest coverage or payload digest mismatch")
    with (ROOT / "ACCEPTANCE_MATRIX.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    if [r["criterion"] for r in rows] != [f"A{i}" for i in range(1, 31)] or any(
            r["status"] not in {"PASS", "PARTIAL", "BLOCKED", "FAIL", "NOT TESTED"} or not r["evidence"]
            for r in rows):
        show_error("invalid acceptance matrix")
    sys.path.insert(0, str(ROOT))
    sys.dont_write_bytecode = True
    from cain_evol.governance import candidate_execution_allowed

    if candidate_execution_allowed():
        show_error("execution gate unexpectedly opened")
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    result = unittest.TextTestRunner().run(suite)
    if not result.wasSuccessful() or result.testsRun < 12:
        show_error("fixture verification failed")
    print(json.dumps({"verifier": "PASS", "readiness": "PARTIAL", "manifest_files": len(files),
                      "tests": result.testsRun, "candidate_executions": 0,
                      "execution_gate": "CLOSED"}, sort_keys=True))


if __name__ == "__main__":
    main()
