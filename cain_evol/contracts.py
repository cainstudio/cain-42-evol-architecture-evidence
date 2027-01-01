"""Pure data contracts. A diff is validated as text, never applied or executed."""
from dataclasses import asdict, dataclass
from datetime import datetime
import hashlib
import json
from pathlib import PurePosixPath
import re


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def digest(value):
    return fingerprint(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                  ensure_ascii=True, allow_nan=False).encode())


def hexhash(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", value) is not None


def text(value, maximum=2048):
    return isinstance(value, str) and 0 < len(value) <= maximum and value == value.strip() \
        and all(ch.isprintable() for ch in value)


def units(value):
    return type(value) is int and 0 < value <= 10**12


def instant(value):
    require(isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value),
            "expected UTC timestamp")
    return datetime.fromisoformat(value)


def path_allowed(path):
    parts = PurePosixPath(path).parts
    return (len(parts) >= 2 and parts[0] == "algorithms" and "/".join(parts) == path
            and all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", part) for part in parts)
            and path.endswith(".py"))


HUNK = re.compile(r"@@ -(\d{1,8})(?:,(\d{1,8}))? \+(\d{1,8})(?:,(\d{1,8}))? @@(?: .*)?")
FAMILIES = ("algorithm-optimization", "software-engineering", "systems-kernels", "security-governance")


def validate_diff(diff):
    require(type(diff) is str and 0 < len(diff) <= 262144 and diff.endswith("\n")
            and all(ch.isprintable() or ch in "\t\n" for ch in diff), "invalid diff encoding or size")
    lines = diff[:-1].split("\n")
    i, paths = 0, set()
    while i < len(lines):
        require(lines[i].startswith("--- ") and i + 2 < len(lines)
                and lines[i + 1].startswith("+++ "), "expected unified file headers")
        a, b = lines[i][4:], lines[i + 1][4:]
        path = b[2:] if b.startswith("b/") else ""
        require(path_allowed(path) and a in ("a/" + path, "/dev/null") and path not in paths,
                "out-of-scope, ambiguous or repeated file")
        paths.add(path)
        i += 2
        changed, end_a, end_b = False, 0, 0
        while i < len(lines) and (match := HUNK.fullmatch(lines[i])):
            start_a, n_a, start_b, n_b = (int(x) if x is not None else 1 for x in match.groups())
            require(start_a >= end_a and start_b >= end_b and (start_a or not n_a)
                    and (start_b or not n_b) and (a != "/dev/null" or (start_a, n_a) == (0, 0)),
                    "invalid or overlapping hunk ranges")
            end_a, end_b = start_a + n_a, start_b + n_b
            i += 1
            while n_a or n_b:
                require(i < len(lines) and lines[i] and lines[i][0] in " +-", "incomplete hunk")
                prefix = lines[i][0]
                n_a -= prefix != "+"
                n_b -= prefix != "-"
                require(n_a >= 0 and n_b >= 0, "hunk length mismatch")
                changed |= prefix != " "
                i += 1
        require(changed, "no changes in diff section")
    return tuple(sorted(paths))


@dataclass(frozen=True, slots=True)
class Proposal:
    candidate: str
    parent: str
    diff: str
    family: str
    intended_change: str
    hypothesis: str
    estimated_units: int
    dependencies: tuple
    provenance: str
    generator: str
    version: str
    timestamp: str
    source_hash: str
    proposal_hash: str

    @classmethod
    def parse(cls, payload):
        require(type(payload) is dict and set(payload) == set(cls.__dataclass_fields__), "proposal schema mismatch")
        require(type(payload["dependencies"]) is list, "invalid dependency list")
        p = cls(**(payload | {"dependencies": tuple(payload["dependencies"])}))
        require(all(identifier(x) for x in (p.candidate, p.parent, p.generator, p.version))
                and p.candidate != p.parent, "invalid identity or self-parent")
        require(p.family in FAMILIES and all(text(x) for x in (p.intended_change, p.hypothesis, p.provenance)),
                "invalid family or missing provenance")
        require(units(p.estimated_units), "invalid estimated compute")
        require(len(p.dependencies) <= 32 and all(isinstance(d, str) and
                re.fullmatch(r"[A-Za-z0-9_.-]{1,96}==[A-Za-z0-9_.+-]{1,64}", d) for d in p.dependencies)
                and len({d.split("==")[0].lower().replace("_", "-").replace(".", "-")
                         for d in p.dependencies}) == len(p.dependencies), "dependencies must be pinned and distinct")
        instant(p.timestamp)
        require(hexhash(p.source_hash) and hexhash(p.proposal_hash), "invalid digest")
        require(digest({k: v for k, v in payload.items() if k != "proposal_hash"}) == p.proposal_hash,
                "proposal digest mismatch")
        validate_diff(p.diff)
        return p

    def payload(self):
        return asdict(self) | {"dependencies": list(self.dependencies)}


@dataclass(frozen=True, slots=True)
class EvaluationConfig:
    evaluator: str
    benchmark_hash: str
    scorer_hash: str
    split_hash: str
    families: tuple
    budget: int

    def __post_init__(self):
        require(identifier(self.evaluator) and all(hexhash(x) for x in
                (self.benchmark_hash, self.scorer_hash, self.split_hash)) and units(self.budget),
                "invalid evaluation contract")
        require(type(self.families) is tuple and self.families and
                all(x in FAMILIES for x in self.families) and len(set(self.families)) == len(self.families),
                "invalid frozen family list")

    @property
    def identity(self):
        return digest(asdict(self))
