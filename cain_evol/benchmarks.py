"""Future benchmark metadata; no registration grants execution authority."""
from dataclasses import dataclass
import re

from .contracts import FAMILIES, hexhash, identifier, require, text, units


@dataclass(frozen=True, slots=True)
class BenchmarkSpec:
    family: str
    repository: str
    commit: str
    license_id: str
    dataset_version: str
    oracle_hash: str
    development_hash: str
    holdout_hash: str
    contamination_risks: str
    budget: int
    baselines: tuple
    reproduction: str

    def __post_init__(self):
        require(self.family in FAMILIES and isinstance(self.repository, str)
                and re.fullmatch(r"https://[a-zA-Z0-9.-]+(?:/[a-zA-Z0-9_.-]+){2,8}", self.repository)
                and isinstance(self.commit, str) and re.fullmatch(r"[a-f0-9]{40}", self.commit)
                and identifier(self.license_id) and self.license_id not in {"UNKNOWN", "NOASSERTION"}
                and identifier(self.dataset_version), "unbound benchmark provenance")
        require(all(hexhash(x) for x in (self.oracle_hash, self.development_hash, self.holdout_hash))
                and self.development_hash != self.holdout_hash and units(self.budget)
                and type(self.baselines) is tuple and self.baselines and all(hexhash(x) for x in self.baselines)
                and len(self.baselines) == len(set(self.baselines))
                and text(self.contamination_risks) and text(self.reproduction), "invalid benchmark definition")
