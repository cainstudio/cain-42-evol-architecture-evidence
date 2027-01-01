#!/usr/bin/env python3
"""Verify R1 independently of the original checkout; no candidate code is run."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import math
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PRE = "daa7311d4a72f081e515d5a2b3de4a02008e7484"
PRE_MANIFEST = "6d9aa4ad9a782396432d1aa255a650328c3b194c752f17f1fe489081a40fd484"
MANIFEST = ROOT / "r1/SHA256SUMS"
BASE = ROOT / "r1/evidence/BASELINE.json"
CHANGED = {"cain_evol/evaluation.py", "cain_evol/registry.py"}
SCALES = (100, 1000, 10000, 100000)
METRICS = {"proposal_batch_seconds", "fixture_catalog_seconds", "mock_admission_batch_seconds",
           "duplicate_rejection_seconds", "incremental_archive_ingest_seconds", "verification_seconds",
           "lookup_10000_verified_map_seconds", "adaptive_projection_seconds",
           "pareto_10000_comparisons_seconds", "archive_reconstruction_seconds"}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def sha(bytes_):
    return hashlib.sha256(bytes_).hexdigest()


def hashfile(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def git(*args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")
    return subprocess.check_output(["git", "-C", str(ROOT), *args], env=env)


def manifest(text):
    items = {}
    for line in text.splitlines():
        m = re.fullmatch(r"([a-f0-9]{64})  ([A-Za-z0-9_/.-]+)", line)
        require(m is not None and m[2] not in items and
                all(part not in ("", ".", "..", ".git") for part in m[2].split("/")), "invalid manifest")
        items[m[2]] = m[1]
    require(items, "empty manifest")
    return items


def baseline():
    frozen = git("show", f"{PRE}:SHA256SUMS")
    require(sha(frozen) == PRE_MANIFEST, "unexpected baseline manifest root")
    hashes = manifest(frozen.decode()) | {"SHA256SUMS": PRE_MANIFEST}
    tree = {}
    for row in git("ls-tree", "-rz", "--long", PRE).split(b"\0"):
        if not row:
            continue
        head, filename = row.split(b"\t", 1)
        mode, kind, oid, size = head.split()
        path = filename.decode()
        require(mode == b"100644" and kind == b"blob" and path in hashes, "unexpected baseline tree entry")
        data = git("cat-file", "blob", oid.decode())
        require(len(data) == int(size) and hashes[path] == sha(data), "baseline blob mismatch")
        tree[path] = {"sha256": hashes[path], "git_blob": oid.decode(), "bytes": int(size)}
    require(tree.keys() == hashes.keys(), "baseline coverage mismatch")
    return {"commit": PRE, "predecessor_manifest": PRE_MANIFEST, "files": tree,
            "starting_status": "clean clone; no remote",
            "starting_branch": "d8pre-r1/autonomous-evolution-hardening"}


def scan():
    files = {}

    def fail(exc):
        raise exc

    for directory, dirs, names in os.walk(ROOT, onerror=fail, followlinks=False):
        parent = Path(directory)
        if parent == ROOT and ".git" in dirs:
            dirs.remove(".git")
        require(not any((parent / d).is_symlink() for d in dirs), "symlinked payload directory")
        for name in names:
            path = parent / name
            require(path.is_file() and not path.is_symlink(), "invalid payload file type")
            if path != MANIFEST:
                files[path.relative_to(ROOT).as_posix()] = hashfile(path)
    return dict(sorted(files.items()))


def scale_results():
    data = []
    for n in SCALES:
        path = ROOT / f"r1/evidence/scale-{n}.json"
        row = json.loads(path.read_text())
        require(row["candidates"] == n and row["receipts"] == 2 * n and row["events"] == 1 + 3 * n
                and row["synthetic_only"] is True and set(row["seconds"]) == METRICS
                and all(type(v) in (float, int) and math.isfinite(v) and v >= 0 for v in row["seconds"].values())
                and all(re.fullmatch(r"[a-f0-9]{64}", row[k]) for k in ("head", "archive_hash"))
                and 0 < row["retained"] <= n and row["peak_rss_kib"] > 0 and row["sqlite_bytes"] > 0,
                f"invalid scale receipt: {n}")
        data.append(row)
    return data


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--record-baseline", action="store_true")
    p.add_argument("--seal", action="store_true")
    p.add_argument("--expect-manifest")
    args = p.parse_args()
    if args.record_baseline:
        with BASE.open("x") as f:
            json.dump(baseline(), f, indent=2, sort_keys=True)
            f.write("\n")
        return
    payload = scan()
    if args.seal:
        with MANIFEST.open("x") as f:
            f.writelines(f"{value}  {path}\n" for path, value in payload.items())
        return
    require(args.expect_manifest is None or hashfile(MANIFEST) == args.expect_manifest, "manifest pin mismatch")
    require(manifest(MANIFEST.read_text()) == payload, "payload mismatch or unexpected file")
    pinned = baseline()
    require(json.loads(BASE.read_text()) == pinned
            and git("merge-base", "HEAD", PRE).decode().strip() == PRE, "invalid baseline ancestry or inventory")
    changed = {f for f, row in pinned["files"].items() if payload.get(f) != row["sha256"]}
    require(changed == CHANGED, "unapproved change to inherited files")
    with (ROOT / "r1/ACCEPTANCE_MATRIX.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    require([r["criterion"] for r in rows] == [f"A{x}" for x in range(1, 34)]
            and all(r["status"] in {"PASS", "PARTIAL", "BLOCKED", "FAIL", "NOT TESTED"}
                    and r["basis"] for r in rows), "invalid acceptance matrix")
    sys.path.insert(0, str(ROOT))
    sys.dont_write_bytecode = True
    from cain_evol.governance import candidate_execution_allowed
    from scripts.benchmark_r1 import measure

    require(not candidate_execution_allowed(), "candidate execution gate opened")
    sizes = scale_results()
    with tempfile.TemporaryDirectory(prefix="verify-r1-synthetic-") as scratch:
        repeat = measure(100, scratch)
    require(all(repeat[key] == sizes[0][key] for key in ("head", "archive_hash", "retained", "archive_cells")),
            "synthetic replay identity drift")
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    result = unittest.TextTestRunner().run(suite)
    require(result.wasSuccessful() and result.testsRun >= 22, "synthetic suite failed")
    print(json.dumps({"verifier": "PASS", "readiness": "PARTIAL", "previous_files": len(pinned["files"]),
                      "manifest_files": len(payload), "tests": result.testsRun,
                      "recorded_synthetic_scales": list(SCALES), "replayed_synthetic_scale": 100,
                      "execution_gate": "CLOSED", "candidate_executions": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
