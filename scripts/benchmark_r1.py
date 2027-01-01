#!/usr/bin/env python3
"""Measure a local synthetic registry/archive workload; arguments are record counts."""
from dataclasses import asdict
import json
from pathlib import Path
import platform
import resource
import sqlite3
import sys
import tempfile
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cain_evol.adaptive import AdaptivePolicy, FixtureTrust, authenticated_records, project, reconstruct_adaptive
from cain_evol.archive import dominates
from cain_evol.contracts import EvaluationConfig, FAMILIES, digest, fingerprint
from cain_evol.evaluation import Fixture, FixtureEvaluator, mock_signed_result
from cain_evol.governance import Permit, sign
from cain_evol.registry import Registry

AUTHOR = b"public synthetic scale authorizer fixture"
CHECKER = b"public synthetic scale evaluator fixture"
ROLES = ("demo-proposer", "demo-authorizer", "demo-executor", "demo-verifier")
FIRST = "2027-01-01T00:00:00Z"
NOW = "2027-01-01T00:00:01Z"
END = "2027-01-01T00:01:00Z"
DIFF = "--- a/algorithms/demo.py\n+++ b/algorithms/demo.py\n@@ -1 +1 @@\n-old\n+opaque\n"


def source(i):
    return f"opaque synthetic identity #{i}".encode()


def payload(i):
    raw = source(i)
    p = dict(candidate=f"c{i}", parent="base" if i < 12 else f"c{i % 12}", diff=DIFF,
             family=FAMILIES[0], intended_change="Inert fixture", hypothesis="No performance claim",
             estimated_units=2, dependencies=[], provenance="Local synthetic scale record",
             generator="test", version="v1", timestamp=FIRST, source_hash=fingerprint(raw))
    return p | {"proposal_hash": digest(p)}, raw


def evaluator(n, version):
    table = tuple(Fixture(fingerprint(source(i)), version,
                          (900, 700 + i % 149, 400 + (i % 7) * 67, 500 + i % 90,
                           700 + i % 131, 300 + i % 230, 800 + i % 199, 800, 900))
                  for i in range(n))
    config = EvaluationConfig(f"scale-{version}", digest([asdict(f) for f in table]),
                              digest("frozen synthetic scorer"), digest(("synthetic split", version)),
                              (FAMILIES[0],), 10)
    return FixtureEvaluator(config, table)


def admission(i, fixture):
    p, raw = payload(i)
    permit = Permit(f"{fixture.config.evaluator}-{i}", *ROLES, p["candidate"], p["proposal_hash"],
                    p["source_hash"], fixture.config.identity, p["family"], 4, FIRST, END)
    receipt, signed = mock_signed_result(fixture, permit, CHECKER)
    return dict(permit=permit, permit_mac=sign(asdict(permit), AUTHOR), authorizer_key=AUTHOR,
                receipt=receipt, receipt_mac=signed, evaluator_key=CHECKER, evaluator=fixture,
                now=NOW, roles=ROLES, opaque_bytes=raw)


def measure(count, parent):
    times = {}

    def timed(name, action):
        t = perf_counter()
        result = action()
        times[name] = perf_counter() - t
        return result

    with tempfile.TemporaryDirectory(prefix="cain-synthetic-", dir=parent) as loc:
        db = Path(loc) / "synthetic.sqlite"
        reg = Registry(db)
        try:
            reg.seed("base", b"public opaque baseline")
            timed("proposal_batch_seconds", lambda: reg.submit_batch(payload(i) for i in range(count - 1)))
            fixtures = timed("fixture_catalog_seconds", lambda: [evaluator(count, g) for g in (2, 3)])
            trust = {ev.config.identity: FixtureTrust(ev, ROLES, AUTHOR, CHECKER) for ev in fixtures}
            timed("mock_admission_batch_seconds", lambda: reg.record_mock_batch(
                admission(i, e) for i in range(count - 1) for e in fixtures))
            # This append measures one duplicate rejection against an existing on-disk registry.
            began = perf_counter()
            try:
                reg.submit(*payload(0))
            except ValueError as exc:
                if "duplicate" not in str(exc):
                    raise
            else:
                raise RuntimeError("duplicate was accepted")
            times["duplicate_rejection_seconds"] = perf_counter() - began

            def insert():
                reg.submit(*payload(count - 1))
                return reg.record_mock_batch(admission(count - 1, ev) for ev in fixtures)

            head = timed("incremental_archive_ingest_seconds", insert)
            records = timed("verification_seconds", lambda: authenticated_records(reg, head, trust))
            query = tuple(f"c{i % count}" for i in range(10000))
            found = timed("lookup_10000_verified_map_seconds", lambda: sum(key in records for key in query))
            if found != len(query):
                raise RuntimeError("lookup unexpectedly failed")
            expected = timed("adaptive_projection_seconds", lambda: project(records, head, AdaptivePolicy()))
            vectors = [tuple(x["receipt"]["scores"]) for r in records.values() for x in r["evaluations"][:1]][:128]
            timed("pareto_10000_comparisons_seconds", lambda: sum(
                dominates(vectors[i % len(vectors)], vectors[(i + 1) % len(vectors)]) for i in range(10000)))
            del records
            result = timed("archive_reconstruction_seconds", lambda: reconstruct_adaptive(reg, head, trust))
            if result != expected:
                raise RuntimeError("unexpected reconstruction drift")
            return {"candidates": count, "receipts": count * 2, "archive_cells": len(result["cells"]),
                    "retained": sum(len(c["retained"]) for c in result["cells"].values()),
                    "events": 1 + count * 3, "sqlite_bytes": db.stat().st_size, "seconds": times,
                    "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    "head": head, "archive_hash": result["sha256"]}
        finally:
            reg.close()


if __name__ == "__main__":
    n = int(sys.argv[1])
    if n not in (100, 1000, 10000, 100000):
        raise SystemExit("use one of 100, 1000, 10000, 100000")
    print(json.dumps({"python": platform.python_version(), "system": platform.system(),
                      "machine": platform.machine(), "sqlite": sqlite3.sqlite_version,
                      "synthetic_only": True, **measure(n, sys.argv[2] if len(sys.argv) > 2 else None)},
                     sort_keys=True))
