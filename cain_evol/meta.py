"""Compare synthetic improver summaries, never execute or validate a real improver."""
from dataclasses import dataclass
from statistics import mean

from .contracts import hexhash, identifier, require, units

ARMS = ("parent", "modified", "static", "random", "mutation", "archive", "diagnosis")


@dataclass(frozen=True, slots=True)
class Improver:
    arm: str
    identity: str
    source_hash: str
    mechanism_hash: str

    def __post_init__(self):
        require(self.arm in ARMS and identifier(self.identity) and hexhash(self.source_hash)
                and hexhash(self.mechanism_hash), "invalid improver identity")


@dataclass(frozen=True, slots=True)
class Block:
    family: str
    seed: int
    allocated: int
    measured: int
    evaluation_units: int
    before: int
    after: int
    proposals: int
    accepted: int
    transferred: int
    diversity_cells: int

    def __post_init__(self):
        require(identifier(self.family) and type(self.seed) is int and 0 <= self.seed <= 2**32 - 1
                and units(self.allocated) and self.measured == self.allocated and units(self.measured)
                and all(type(x) is int for x in (self.evaluation_units, self.before, self.after,
                                                self.proposals, self.accepted, self.transferred,
                                                self.diversity_cells))
                and 0 <= self.evaluation_units <= self.measured and 0 <= self.before <= 1000
                and 0 <= self.after <= 1000
                and 0 <= self.transferred <= self.accepted <= self.proposals <= self.allocated
                and 0 <= self.diversity_cells <= self.accepted, "invalid meta block or mismatched compute")


def compare_mock(improvers, rows, heldout_families, development_families, seeds):
    require(type(improvers) is tuple and all(type(i) is Improver for i in improvers)
            and len(improvers) == len(ARMS)
            and {i.arm for i in improvers} == set(ARMS)
            and len({i.identity for i in improvers}) == len(ARMS), "incomplete or duplicate improvers")
    definitions = {i.arm: i for i in improvers}
    require(definitions["parent"].mechanism_hash != definitions["modified"].mechanism_hash
            and definitions["parent"].source_hash != definitions["modified"].source_hash,
            "no distinct modified improver mechanism recorded")
    require(type(heldout_families) is tuple and len(set(heldout_families)) == len(heldout_families) >= 2
            and len(seeds) == len(set(seeds)) >= 2
            and not (set(development_families) & set(heldout_families)), "invalid holdout or seed policy")
    require(set(rows) == set(ARMS), "unplanned comparison arms")
    grid = {(family, seed) for family in heldout_families for seed in seeds}
    tables = {}
    for arm, values in rows.items():
        require(all(type(b) is Block for b in values), "invalid meta observations")
        tables[arm] = {(b.family, b.seed): b for b in values}
        require(len(tables[arm]) == len(values) and set(tables[arm]) == grid, "missing or duplicate meta block")
    parent = tables["parent"]
    for arm, table in tables.items():
        require(all((b.before, b.allocated) == (parent[k].before, parent[k].allocated)
                    for k, b in table.items()), f"mismatched starting point or compute: {arm}")
    results = {}
    for arm, table in tables.items():
        blocks = [table[k] for k in sorted(grid)]
        scores = {(b.family, b.seed): (b.after - b.before) / (1000 * b.measured) for b in blocks}
        results[arm] = {"improvement_per_unit": mean(scores.values()),
                        "by_family": {f: mean(scores[f, s] for s in seeds) for f in heldout_families},
                        "by_seed": {s: mean(scores[f, s] for f in heldout_families) for s in seeds},
                        "regressions": sum(b.after < b.before for b in blocks),
                        "acceptances": sum(b.accepted for b in blocks),
                        "proposals": sum(b.proposals for b in blocks),
                        "transfers": sum(b.transferred for b in blocks),
                        "diversity_cells_mean": mean(b.diversity_cells for b in blocks),
                        "evaluation_units": sum(b.evaluation_units for b in blocks)}
    return {"mode": "SYNTHETIC_ONLY", "arms": results, "scientific_claim": "NOT_TESTED"}
