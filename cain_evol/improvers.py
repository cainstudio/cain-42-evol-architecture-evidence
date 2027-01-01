"""Versioned improver identities and auditable synthetic meta-optimization."""
from dataclasses import asdict, dataclass
from statistics import mean, variance

from .contracts import digest, hexhash, identifier, require, units
from .meta import Block

ARMS = ("static", "random", "parent", "modified", "mutation", "selection", "hybrid")


@dataclass(frozen=True, slots=True)
class ImproverSpec:
    name: str
    version: str
    parent: str
    mechanism: str
    provenance: str
    search: str
    proposal: str
    mutation: str
    selection: str
    archive: str
    memory: str
    allocation: str
    stopping: str
    budget: int

    def __post_init__(self):
        require(all(identifier(x) for x in (self.name, self.version, self.search, self.proposal,
                self.mutation, self.selection, self.archive, self.memory, self.allocation, self.stopping))
                and all(hexhash(x) for x in (self.provenance, self.mechanism))
                and (self.parent == "" or hexhash(self.parent)) and units(self.budget), "invalid improver specification")

    @property
    def identity(self):
        return digest(asdict(self))


def improver_index(specs):
    index = {}
    versions = set()
    for spec in specs:
        require(type(spec) is ImproverSpec and (spec.name, spec.version) not in versions
                and (not spec.parent or spec.parent in index), "duplicate improver or missing pinned parent")
        versions.add((spec.name, spec.version))
        index[spec.identity] = spec
    return index


@dataclass(frozen=True, slots=True)
class MetaFixture:
    block: Block
    memory_peak: int

    def __post_init__(self):
        require(type(self.block) is Block and units(self.memory_peak), "invalid synthetic resource telemetry")


def compare_improvers(specs, arms, fixtures, *, development, holdouts, seeds):
    index = improver_index(specs)
    require(set(arms) == set(fixtures) == set(ARMS) and len(set(arms.values())) == len(ARMS)
            and set(arms.values()) <= index.keys(), "missing, duplicate or unknown arm")
    require(all(type(x) is tuple for x in (development, holdouts, seeds))
            and len(set(holdouts)) == len(holdouts) >= 2 and not set(development) & set(holdouts)
            and all(identifier(f) for f in (*development, *holdouts))
            and len(set(seeds)) == len(seeds) >= 2 and all(type(s) is int and s >= 0 for s in seeds),
            "invalid balanced unseen-family grid")
    require(index[arms["modified"]].parent == arms["parent"], "modified arm does not descend from frozen parent")
    grid = {(f, s) for f in holdouts for s in seeds}
    results = {}
    anchor = {}
    for arm in ("parent", *[a for a in ARMS if a != "parent"]):
        spec = index[arms[arm]]
        table = {}
        for row in fixtures[arm]:
            require(type(row) is MetaFixture, "invalid meta evidence")
            b = row.block
            k = b.family, b.seed
            require(k not in table and k in grid and b.allocated == spec.budget, "invalid cell or unmatched budget")
            if arm == "parent":
                anchor[k] = (b.before, b.allocated)
            require((b.before, b.allocated) == anchor[k], "unmatched compute or initial solver")
            table[k] = row
        require(table.keys() == grid, "missing balanced meta cell")
        normalized = {k: (r.block.after - r.block.before) / (1000 * r.block.measured) for k, r in table.items()}
        blocks = [table[k].block for k in sorted(grid)]
        seed_values = {s: mean(normalized[f, s] for f in holdouts) for s in sorted(seeds)}
        proposals = sum(b.proposals for b in blocks)
        accepted = sum(b.accepted for b in blocks)
        results[arm] = {"spec": spec.identity, "gain_per_unit": mean(seed_values.values()),
                        "gain_by_family": {f: mean(normalized[f, s] for s in seeds) for f in sorted(holdouts)},
                        "gain_by_seed": seed_values, "seed_variance": variance(seed_values.values()),
                        "improvement_yield": sum(b.after > b.before for b in blocks) / len(blocks),
                        "acceptance_rate": accepted / proposals if proposals else None,
                        "regression_rate": sum(b.after < b.before for b in blocks) / len(blocks),
                        "diversity_mean": mean(b.diversity_cells for b in blocks),
                        "transfer_rate": sum(b.transferred for b in blocks) / accepted if accepted else None,
                        "accepted_per_unit": accepted / sum(b.measured for b in blocks),
                        "peak_memory": max(row.memory_peak for row in table.values()),
                        "evaluation_cost": sum(b.evaluation_units for b in blocks)}
    parent, modified = (index[arms[x]] for x in ("parent", "modified"))
    return {"mode": "SYNTHETIC_ONLY", "arms": results, "asserted_change":
            "CONFIGURATION_OR_VERSION_ONLY" if parent.mechanism == modified.mechanism else "MECHANISM_DIGEST_CHANGED",
            "real_superiority": "NOT_TESTED"}
