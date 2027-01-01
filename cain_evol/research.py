"""Link frozen mock evidence to research plans and preserve failure diagnoses."""
from dataclasses import asdict, dataclass
import json
import sqlite3

from .adaptive import verify_selection
from .contracts import digest, hexhash, require, text
from .experiments import ExperimentLog, ExperimentSpec, canonical
from .improvers import improver_index
from .registry import GENESIS, event_hash

DIAGNOSES = {
    "INCORRECT_REASONING": "Does a separately frozen reasoning check reduce incorrect outputs?",
    "INVALID_COMPOSITION": "Does dependency-aware composition reject invalid structures?",
    "TYPE_MISMATCH": "Does stronger type checking prevent invalid connections?",
    "RESOURCE_EXHAUSTION": "Does resource-aware selection reduce budget failures at matched compute?",
    "OVERFITTING": "Does the proposed policy improve on independently selected unseen families?",
    "NEGATIVE_TRANSFER": "Does frozen incompatibility screening reduce harmful transfer?",
    "REGRESSION": "Does an unchanged regression suite reject the proposed change?",
    "EVALUATION_INCONSISTENCY": "Do independently locked scorers agree on the same approved fixture?",
    "INVALID_PROVENANCE": "Does provenance verification establish a complete evidence chain?",
    "GOVERNANCE_REJECTION": "Does the proposed control preserve denial on out-of-scope work?",
    "STATISTICAL_INSUFFICIENCY": "Would a prospectively powered matched design reduce uncertainty?",
    "REPRODUCIBILITY_FAILURE": "Does exact replay agree under predeclared runtime constraints?",
}


@dataclass(frozen=True, slots=True)
class Failure:
    category: str
    scope_hash: str
    evidence_hash: str
    observation: str

    def __post_init__(self):
        require(self.category in DIAGNOSES and hexhash(self.scope_hash) and hexhash(self.evidence_hash)
                and text(self.observation, 512), "invalid failure or missing evidence")

    @property
    def identity(self):
        return digest(asdict(self))


def hypothesis(failure):
    require(type(failure) is Failure, "unvalidated failure")
    return {"origin": failure.identity, "question": DIAGNOSES[failure.category],
            "disposition": "HYPOTHESIS_ONLY", "requires_independent_evaluation": True}


class FailureLog:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS failures (seq INTEGER PRIMARY KEY, payload TEXT, head TEXT)")

    def close(self):
        self.db.close()

    def verify(self, expected_head):
        require(hexhash(expected_head), "failure head pin required")
        result, head = self._replay()
        require(head == expected_head, "failure history checkpoint mismatch")
        return result

    def _replay(self):
        records, seen, head = [], set(), GENESIS
        for i, (seq, raw, chain) in enumerate(self.db.execute("SELECT * FROM failures ORDER BY seq"), 1):
            row = json.loads(raw)
            failure = Failure(**row["failure"])
            require(i == seq and failure.identity not in seen and row["hypothesis"] == hypothesis(failure)
                    and chain == event_hash(seq, head, row), "corrupt failure history")
            records.append(row)
            seen.add(failure.identity)
            head = chain
        return records, head

    def append(self, failure):
        require(type(failure) is Failure, "invalid failure record")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            records, head = self._replay()
            require(all(digest(r["failure"]) != failure.identity for r in records), "duplicate failure evidence")
            row = canonical({"failure": asdict(failure), "hypothesis": hypothesis(failure)})
            seq = len(records) + 1
            new_head = event_hash(seq, head, row)
            self.db.execute("INSERT INTO failures VALUES (?, ?, ?)", (seq, json.dumps(row), new_head))
            self.db.commit()
            return new_head
        except BaseException:
            self.db.rollback()
            raise


def open_linked_experiment(path, *, plan, oracle, evaluator_key, archive, archive_pin,
                           registry, trusted, archive_policy, improvers):
    require(type(plan) is ExperimentSpec and hexhash(archive_pin) and plan.archive_hash == archive_pin
            and archive["sha256"] == archive_pin, "unbound experiment archive")
    verify_selection(archive, registry, plan.registry_head, trusted, archive_policy)
    frozen_improvers = improver_index(improvers)
    admissible = set(frozen_improvers)
    records = registry.verify(plan.registry_head)[0]
    admissible.update(records[c]["proposal"]["proposal_hash"] for c in archive["selected"])
    require(all(ref in admissible for _, ref in plan.arms), "unverified selection or improver identity")
    return ExperimentLog(path, plan, oracle, evaluator_key)


def transfer_failure(assessment):
    body = {k: v for k, v in assessment.items() if k != "sha256"}
    require(digest(body) == assessment.get("sha256") and assessment.get("status") in
            {"ABSTAIN_INCOMPATIBLE", "ABSTAIN_INSUFFICIENT_EVIDENCE"}, "unverified failed transfer record")
    return Failure("NEGATIVE_TRANSFER", assessment["registry_head"], assessment["sha256"],
                   assessment["status"])
