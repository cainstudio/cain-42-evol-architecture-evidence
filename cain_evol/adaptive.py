"""Authenticated synthetic archive projection; no permission to run candidates."""
from collections import Counter, defaultdict
from dataclasses import dataclass

from .archive import dominates
from .contracts import Proposal, digest, hexhash, require
from .evaluation import FixtureEvaluator, Receipt, verify_result
from .governance import Permit, check_permit
from .registry import hmac_keys_distinct


@dataclass(frozen=True, slots=True)
class FixtureTrust:
    evaluator: object
    roles: tuple
    authorizer_key: bytes
    evaluator_key: bytes

    def __post_init__(self):
        require(type(self.evaluator) is FixtureEvaluator and type(self.roles) is tuple and len(self.roles) == 4
                and hmac_keys_distinct(self.authorizer_key, self.evaluator_key)
                and min(len(self.authorizer_key), len(self.evaluator_key)) >= 16, "invalid fixture trust")


def authenticated_records(registry, expected_head, trusted):
    require(hexhash(expected_head), "externally pinned registry head required")
    records, _, _ = registry.verify(expected_head)
    receipt_ids = set()
    for candidate, record in records.items():
        if not record["evaluations"]:
            continue
        proposal = Proposal.parse(record["proposal"])
        for event in record["evaluations"]:
            raw = event["receipt"]
            scope = trusted.get(raw["evaluator_hash"])
            require(type(scope) is FixtureTrust and scope.evaluator.config.identity == raw["evaluator_hash"],
                    "missing trusted evaluation provenance")
            permit = Permit(**event["permit"])
            receipt = Receipt(**(raw | {"scores": tuple(raw["scores"])}))
            check_permit(permit, event["permit_signature"], scope.authorizer_key, proposal,
                         scope.evaluator.config, event["admitted_at"], record["source_hash"], scope.roles)
            verify_result(receipt, event["signature"], scope.evaluator_key, scope.evaluator, permit)
            require(receipt.identity == event["receipt_hash"] and receipt.identity not in receipt_ids,
                    "invalid or duplicate evaluation reference")
            receipt_ids.add(receipt.identity)
            event["split_hash"] = scope.evaluator.config.split_hash
    return records


@dataclass(frozen=True, slots=True)
class AdaptivePolicy:
    minimum_capacity: int = 2
    maximum_capacity: int = 8
    threshold: int = 700

    def __post_init__(self):
        require(all(type(x) is int for x in (self.minimum_capacity, self.maximum_capacity, self.threshold))
                and 2 <= self.minimum_capacity <= self.maximum_capacity <= 16
                and 0 <= self.threshold <= 1000, "invalid archive policy")


def bucket(x):
    return min(x // 200, 4)


def retention(entries, capacity):
    # Dominance is computed over distinct vectors, with best-first pruning.
    vectors = {}
    for row in entries:
        vectors.setdefault(row["scores"], row)
    frontier = []
    for scores in sorted(vectors, key=lambda v: (-sum(v), v)):
        if not any(dominates(existing["scores"], scores) for existing in frontier):
            frontier.append(vectors[scores])
    targets = [max(entries, key=lambda r: (r["scores"][idx], rank(r))) for idx in (1, 2, 3, 4, 5)]
    selected = []
    # Keep at least one generalist and one distinct specialist before exploring other vectors.
    for row in [max(entries, key=rank), *targets, *sorted(frontier, key=rank, reverse=True)]:
        if row not in selected and len(selected) < capacity:
            selected.append(row)
    return selected, len(frontier)


def rank(row):
    v = row["scores"]
    return (min(v[0], v[1], v[4]), row["novelty"], v[5], v[2], v[3], v[8],
            sum(v[:7]), row["source_hash"])


def project(records, head, policy):
    """Internal pure projection of externally authenticated registry state."""
    pools, aliases, rejected, lineages = defaultdict(list), {}, {}, {}
    for cid, candidate in records.items():
        parent = candidate["parent"]
        lineages[cid] = cid if parent is None or records[parent]["parent"] is None else lineages[parent]
        if candidate["kind"] == "ROOT":
            continue
        by_benchmark = {}
        conflict = False
        by_split = {}
        for event in candidate["evaluations"]:
            r = event["receipt"]
            val = (tuple(r["scores"]), r["failure"])
            prior = by_benchmark.setdefault(r["benchmark_hash"], val)
            split_prior = by_split.setdefault(event["split_hash"], val)
            conflict |= val != prior or val != split_prior
        if conflict:
            rejected[cid] = "CONFLICTING_BENCHMARK_EVIDENCE"
            continue
        if candidate["status"] != "MOCK_ELIGIBLE" or min(len(by_benchmark), len(by_split)) < 2:
            rejected[cid] = "NEGATIVE_OR_INSUFFICIENT_EVIDENCE"
            continue
        scores = tuple(min(v) for v in zip(*(v[0] for v in by_benchmark.values()), strict=True))
        if min(scores[:2]) < policy.threshold:
            rejected[cid] = "BELOW_FROZEN_THRESHOLD"
            continue
        family = candidate["proposal"]["family"]
        # Do not use claimed novelty, source size, or arbitrary proposal labels.
        descriptor = tuple(bucket(scores[i]) for i in (1, 2, 3, 4, 5))
        signature = (family, tuple(sorted((b, v[0][:7]) for b, v in by_benchmark.items())))
        entry = {"candidate": cid, "source_hash": candidate["source_hash"], "scores": scores,
                 "descriptor": descriptor, "lineage": lineages[cid],
                 "evidence": sorted(x["receipt_hash"] for x in candidate["evaluations"])}
        prior = aliases.get(signature)
        if prior is None or cid < prior["candidate"]:
            if prior is not None:
                rejected[prior["candidate"]] = "BEHAVIORAL_ALIAS"
            aliases[signature] = entry
        else:
            rejected[cid] = "BEHAVIORAL_ALIAS"
    for (family, _), entry in aliases.items():
        _, efficiency, memory, _, transfer = entry["descriptor"]
        cell = f"{family}:{efficiency}:{memory}:{transfer}"
        pools[cell].append(entry)
    cells = {}
    for cell, pool in sorted(pools.items()):
        counts = Counter(e["descriptor"] for e in pool)
        strata = defaultdict(set)
        for entry in pool:
            strata[entry["descriptor"]].add(entry["lineage"])
        for entry in pool:
            desc = entry["descriptor"]
            entry["novelty"] = 1000 // counts[desc]
        capacity = min(policy.maximum_capacity,
                       max(policy.minimum_capacity, len(counts) + max(map(len, strata.values())) - 1))
        kept, frontier_size = retention(pool, capacity)
        survivors = {r["candidate"] for r in kept}
        rejected.update({r["candidate"]: "NOT_RETAINED" for r in pool if r["candidate"] not in survivors})
        cells[cell] = {"population": len(pool), "capacity": capacity, "descriptor_occupancy": len(counts),
                       "lineages": len({e["lineage"] for e in pool}), "pareto_vectors": frontier_size,
                       "retained": kept}
    selection = []
    used = set()
    for cell in cells.values():
        choices = sorted(cell["retained"], key=rank, reverse=True)
        row = next((r for r in choices if r["lineage"] not in used), choices[0])
        used.add(row["lineage"])
        selection.append(row["candidate"])
    manifest = {"head": head, "cells": cells, "excluded": rejected, "selected": selection,
                "mode": "SYNTHETIC_ONLY", "execution": False}
    return manifest | {"sha256": digest(manifest)}


def reconstruct_adaptive(registry, expected_head, trusted, policy=AdaptivePolicy()):
    return project(authenticated_records(registry, expected_head, trusted), expected_head, policy)


def verify_selection(snapshot, registry, expected_head, trusted, policy=AdaptivePolicy()):
    require(snapshot == reconstruct_adaptive(registry, expected_head, trusted, policy),
            "archive snapshot or selection is not authorized by the pinned fixture evidence")
