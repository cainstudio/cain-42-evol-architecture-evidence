"""Conservative structural transfer assessment, not functional equivalence."""
from dataclasses import asdict, dataclass
from fractions import Fraction

from .composition import facts, names
from .contracts import digest, hexhash, identifier, require, units


@dataclass(frozen=True, slots=True)
class Domain:
    name: str
    representation: str
    input_type: str
    output_type: str
    invariants: tuple
    facts: tuple
    causal_edges: tuple
    budget: int
    memory: int
    provenance: str

    def __post_init__(self):
        require(all(identifier(v) for v in (self.name, self.representation, self.input_type, self.output_type))
                and names(self.invariants) and facts(self.facts) and units(self.budget)
                and units(self.memory) and hexhash(self.provenance)
                and type(self.causal_edges) is tuple
                and all(type(e) is tuple and len(e) == 2 and e[0] != e[1]
                        and all(identifier(v) for v in e) for e in self.causal_edges)
                and len(set(self.causal_edges)) == len(self.causal_edges), "invalid domain evidence")

    @property
    def identity(self):
        return digest(asdict(self))


def assess(source, target, *, candidate_hash, registry, expected_head, candidate,
           requires, ensures, necessary_edges, work, memory):
    require(type(source) is Domain and type(target) is Domain and source.identity != target.identity
            and hexhash(candidate_hash) and hexhash(expected_head)
            and facts(requires) and facts(ensures) and units(work) and units(memory), "invalid transfer case")
    require(type(necessary_edges) is tuple and all(e in source.causal_edges for e in necessary_edges),
            "unsupported source causal dependency")
    candidate_data = registry.verify(expected_head)[0].get(candidate)
    require(candidate_data is not None and candidate_data["source_hash"] == candidate_hash,
            "source candidate lineage is unverified")
    expected = dict(requires)
    observed = dict(target.facts)
    require(all(dict(source.facts).get(k) == v for k, v in requires), "unverified source precondition")
    conflicts = [k for k, v in (*requires, *ensures) if k in observed and observed[k] != v]
    missing = sorted(expected.keys() - observed.keys())
    dependency_gaps = sorted(set(necessary_edges) - set(target.causal_edges))
    shared = sorted(set(source.invariants) & set(target.invariants))
    union = set(source.invariants) | set(target.invariants)
    overlap = Fraction(len(shared), len(union)) if union else Fraction()
    blockers = []
    if (source.representation, source.input_type, source.output_type) != (
            target.representation, target.input_type, target.output_type):
        blockers.append("REPRESENTATION_OR_TYPE_MISMATCH")
    if conflicts:
        blockers.append("ASSUMPTION_CONFLICT")
    if work > target.budget or memory > target.memory:
        blockers.append("RESOURCE_LIMIT")
    verdict = ("ABSTAIN_INCOMPATIBLE" if blockers else "ABSTAIN_INSUFFICIENT_EVIDENCE"
               if missing or dependency_gaps or not necessary_edges or overlap < Fraction(1, 2)
               else "PLAUSIBLE_NOT_VERIFIED")
    result = {"source_domain": source.identity, "target_domain": target.identity,
              "candidate": candidate, "source_hash": candidate_hash, "registry_head": expected_head,
              "shared_invariants": shared, "similarity": [overlap.numerator, overlap.denominator],
              "missing_assumptions": missing, "contradictions": sorted(set(conflicts)),
              "dependency_gaps": dependency_gaps, "blocking_reasons": blockers,
              "status": verdict, "transfer_success": "NOT_TESTED"}
    return result | {"sha256": digest(result)}
