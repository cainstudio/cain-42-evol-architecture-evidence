"""Pure projection of an explicitly pinned registry, not an execution queue."""
from collections import defaultdict

from .contracts import digest, hexhash, require
from .evaluation import metrics_ok


def dominates(a, b):
    require(metrics_ok(a) and metrics_ok(b), "invalid Pareto vector")
    return all(x >= y for x, y in zip(a, b)) and any(x > y for x, y in zip(a, b))


def reconstruct(registry, expected_head, width=4):
    require(hexhash(expected_head) and type(width) is int and 0 < width <= 32, "invalid archive policy")
    records, _, _ = registry.verify(expected_head)
    cells = defaultdict(list)
    for identity, r in records.items():
        if r["status"] != "MOCK_ELIGIBLE":
            continue
        rs = [x["receipt"] for x in r["evaluations"]]
        if len({x["benchmark_hash"] for x in rs}) < 2:
            continue
        scores = tuple(min(v) for v in zip(*(x["scores"] for x in rs)))
        if min(scores[:2]) < 700:
            continue
        family = r["proposal"]["family"]
        cell = f"{family}:{min(scores[2] // 250, 3)}:{min(scores[7] // 250, 3)}"
        cells[cell].append((identity, scores, r["source_hash"], r["parent"]))
    result = {}
    for cell, pool in sorted(cells.items()):
        frontier = [p for p in pool if not any(dominates(q[1], p[1]) for q in pool)]
        # Prioritize the weakest dimensions; preserve different behavior cells.
        frontier.sort(key=lambda p: (tuple(-x for x in sorted(p[1])), p[0]))
        result[cell] = [{"candidate": p[0], "scores": list(p[1]), "source_hash": p[2],
                         "parent": p[3]} for p in frontier[:width]]
    body = {"registry_head": expected_head, "width": width, "cells": result}
    return body | {"sha256": digest(body)}


def verify_archive(snapshot, registry, expected_head, width=4):
    require(snapshot == reconstruct(registry, expected_head, width), "archive corrupted or stale")
