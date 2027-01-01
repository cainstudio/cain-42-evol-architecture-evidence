"""Immutable toy score table with no candidate-controlled input or execution."""
from dataclasses import asdict, dataclass, field
from types import MappingProxyType

from .contracts import EvaluationConfig, digest, hexhash, identifier, require, units
from .governance import authenticate, sign

METRICS = ("correctness", "generalization", "efficiency", "memory", "robustness",
           "transfer", "complexity", "diversity", "provenance")
FAILURES = ("NO_FIXTURE", "REGRESSION", "INCORRECT")


def metrics_ok(scores):
    return (type(scores) is tuple and len(scores) == len(METRICS)
            and all(type(x) is int and 0 <= x <= 1000 for x in scores))


@dataclass(frozen=True, slots=True)
class Fixture:
    source_hash: str
    units: int
    scores: tuple
    failure: str = ""

    def __post_init__(self):
        require(hexhash(self.source_hash) and units(self.units) and metrics_ok(self.scores)
                and self.failure in ("", *FAILURES[1:]), "invalid fixture")


@dataclass(frozen=True, slots=True)
class Receipt:
    nonce: str
    candidate: str
    proposal_hash: str
    source_hash: str
    evaluator_hash: str
    benchmark_hash: str
    evaluator: str
    family: str
    measured_units: int
    scores: tuple
    failure: str
    mode: str = "SYNTHETIC_ONLY"

    @property
    def identity(self):
        return digest(asdict(self))


@dataclass(frozen=True, slots=True)
class FixtureEvaluator:
    config: object
    fixtures: tuple
    _by_source: object = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        require(type(self.config) is EvaluationConfig and type(self.fixtures) is tuple
                and all(type(f) is Fixture for f in self.fixtures)
                and len({f.source_hash for f in self.fixtures}) == len(self.fixtures), "invalid fixture snapshot")
        require(digest([asdict(f) for f in self.fixtures]) == self.config.benchmark_hash,
                "fixture table differs from frozen benchmark")
        object.__setattr__(self, "_by_source", MappingProxyType({f.source_hash: f for f in self.fixtures}))

    def result(self, permit):
        fixture = self._by_source.get(permit.source_hash)
        require(fixture is None or fixture.units <= permit.budget, "mock budget exceeded")
        return Receipt(permit.nonce, permit.candidate, permit.proposal_hash, permit.source_hash,
                       self.config.identity, self.config.benchmark_hash, self.config.evaluator, permit.family,
                       fixture.units if fixture else 0, fixture.scores if fixture else (),
                       fixture.failure if fixture else "NO_FIXTURE")


def mock_signed_result(evaluator, permit, fixture_key):
    receipt = evaluator.result(permit)
    return receipt, sign(asdict(receipt), fixture_key)


def verify_result(receipt, signature, fixture_key, evaluator, permit):
    authenticate(asdict(receipt), signature, fixture_key)
    require(type(receipt) is Receipt and identifier(receipt.evaluator)
            and receipt == evaluator.result(permit), "receipt does not match frozen synthetic oracle")
