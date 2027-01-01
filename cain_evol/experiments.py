"""Frozen synthetic research plans and an append-only, replayable lifecycle."""
from dataclasses import asdict, dataclass
import json
import sqlite3
from statistics import mean

from .composition import names
from .contracts import digest, hexhash, identifier, require, text, units
from .governance import authenticate, sign
from .registry import GENESIS, event_hash
from .scheduler import holm, paired


@dataclass(frozen=True, slots=True)
class ExperimentSpec:
    name: str
    question: str
    hypothesis: str
    null: str
    arms: tuple
    groups: tuple
    development: tuple
    holdouts: tuple
    evaluator: str
    criteria_hash: str
    archive_hash: str
    registry_head: str
    budget_per_trial: int
    total_budget: int
    practical_delta_milli: int
    exclusion: tuple = ("FIXTURE_INFRASTRUCTURE_FAILURE",)
    stop: str = "FIXED_GRID_OR_INCOMPLETE"
    procedure: str = "PAIRED_GROUP_SIGN_HOLM"
    keep_negatives: bool = True

    def __post_init__(self):
        require(identifier(self.name) and identifier(self.evaluator)
                and all(text(x) for x in (self.question, self.hypothesis, self.null))
                and all(hexhash(x) for x in (self.criteria_hash, self.archive_hash, self.registry_head)),
                "invalid question or unattested plan identity")
        require(type(self.arms) is tuple and 2 <= len(self.arms) <= 16
                and all(type(a) is tuple and len(a) == 2 and identifier(a[0]) and hexhash(a[1])
                        for a in self.arms)
                and len({name for name, _ in self.arms}) == len({ref for _, ref in self.arms}) == len(self.arms),
                "invalid experimental arms")
        require(type(self.groups) is tuple and 2 <= len(self.groups) <= 128
                and all(type(s) is int and 0 <= s <= 2**32 - 1 for s in self.groups)
                and len(set(self.groups)) == len(self.groups)
                and names(self.development) and names(self.holdouts, False) and 2 <= len(self.holdouts) <= 16
                and not set(self.development) & set(self.holdouts), "invalid frozen seed/family split")
        require(units(self.budget_per_trial) and units(self.total_budget)
                and self.total_budget == len(self.arms) * len(self.groups) * len(self.holdouts) * self.budget_per_trial
                and type(self.practical_delta_milli) is int and 0 < self.practical_delta_milli <= 1000,
                "unmatched or incomplete experiment budget")
        require(self.exclusion == ("FIXTURE_INFRASTRUCTURE_FAILURE",)
                and self.stop == "FIXED_GRID_OR_INCOMPLETE" and self.procedure == "PAIRED_GROUP_SIGN_HOLM"
                and self.keep_negatives is True, "unsupported analysis or stopping rule")

    @property
    def identity(self):
        return digest(asdict(self))

    def accepts(self, arm, family, group):
        return arm in dict(self.arms) and family in self.holdouts and type(group) is int and group in self.groups


@dataclass(frozen=True, slots=True)
class Trial:
    spec: str
    arm: str
    family: str
    group: int

    @property
    def identity(self):
        return digest(asdict(self))


@dataclass(frozen=True, slots=True)
class TrialResult:
    trial: str
    evaluator: str
    criteria: str
    units: int
    score: int | None
    failure: str = ""
    mode: str = "SYNTHETIC_ONLY"


@dataclass(frozen=True, slots=True)
class ExperimentOracle:
    evaluator: str
    fixtures: tuple

    def __post_init__(self):
        require(identifier(self.evaluator) and type(self.fixtures) is tuple
                and all(type(r) is TrialResult and r.evaluator == self.evaluator
                        and hexhash(r.trial) and hexhash(r.criteria) and units(r.units)
                        and r.mode == "SYNTHETIC_ONLY"
                        and (r.failure == "" and type(r.score) is int and 0 <= r.score <= 1000
                             or r.failure == "FIXTURE_INFRASTRUCTURE_FAILURE" and r.score is None)
                        for r in self.fixtures)
                and len({r.trial for r in self.fixtures}) == len(self.fixtures), "invalid experiment oracle")

    @property
    def identity(self):
        return digest({"evaluator": self.evaluator, "fixtures": [asdict(x) for x in self.fixtures]})

    def result(self, trial):
        row = next((r for r in self.fixtures if r.trial == trial.identity), None)
        require(row is not None, "no independent synthetic result")
        return row

    def issue(self, trial, key):
        row = self.result(trial)
        return {"result": asdict(row), "signature": sign(asdict(row), key)}


def summary(spec, trials, outcomes):
    expected = len(spec.arms) * len(spec.holdouts) * len(spec.groups)
    failures = sorted(key for key, value in outcomes.items() if value["failure"])
    report = {"spec": spec.identity, "registered": len(trials), "received": len(outcomes),
              "expected": expected, "failed_trial_ids": failures,
              "missing_trial_ids": sorted(
                  tid for a, _ in spec.arms for f in spec.holdouts for g in spec.groups
                  if (tid := Trial(spec.identity, a, f, g).identity) not in outcomes),
              "units": sum(v["units"] for v in outcomes.values()),
              "scientific_claim": "NOT_TESTED", "comparisons": {}}
    if failures or len(outcomes) != expected:
        return report | {"disposition": "INCOMPLETE"}
    scores = {}
    # Use sums across a fixed family panel within each paired group, not family rows as replicates.
    for arm, _ in spec.arms:
        scores[arm] = {g: sum(outcomes[Trial(spec.identity, arm, f, g).identity]["score"]
                              for f in spec.holdouts) for g in spec.groups}
    base = spec.arms[0][0]
    analysis = {a: paired(scores[base], scores[a], spec.groups, 1000 * len(spec.holdouts),
                          0.05 / (len(spec.arms) - 1)) for a, _ in spec.arms[1:]}
    correction = holm({arm: c["p"] for arm, c in analysis.items()})
    for arm, row in analysis.items():
        row["seed_deltas"] = {str(k): v for k, v in row["seed_deltas"].items()}
        row.update(p_holm=correction[arm], family_deltas={
            f: mean((outcomes[Trial(spec.identity, arm, f, g).identity]["score"]
                     - outcomes[Trial(spec.identity, base, f, g).identity]["score"]) / 1000 for g in spec.groups)
            for f in spec.holdouts})
        row["practical_margin_met"] = row["interval"][0] > spec.practical_delta_milli / 1000
    return report | {"disposition": "MOCK_COMPLETE_NO_SCIENTIFIC_CLAIM", "comparisons": analysis}


def canonical(value):
    return json.loads(json.dumps(value, sort_keys=True, allow_nan=False))


class ExperimentLog:
    def __init__(self, path, spec, oracle, evaluator_key):
        require(type(spec) is ExperimentSpec and type(oracle) is ExperimentOracle
                and spec.evaluator == oracle.evaluator and type(evaluator_key) is bytes
                and len(evaluator_key) >= 16, "untrusted experiment evaluator")
        self.spec, self.oracle, self.key = spec, oracle, evaluator_key
        self.origin = {"specification": canonical(asdict(spec)), "spec": spec.identity,
                       "oracle": oracle.identity}
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS lifecycle "
                        "(seq INTEGER PRIMARY KEY, previous TEXT, event TEXT, chain TEXT)")

    def close(self):
        self.db.close()

    def _entries(self):
        return [(s, p, json.loads(r), h) for s, p, r, h in
                self.db.execute("SELECT * FROM lifecycle ORDER BY seq")]

    def _replay(self, entries, expected_head=None):
        spec, head, stage, trials, outcomes, report = self.spec, GENESIS, "NEW", {}, {}, None
        for i, (seq, parent, event, chain) in enumerate(entries, 1):
            require(seq == i and parent == head and chain == event_hash(seq, head, event), "corrupt experiment history")
            action, payload = event["action"], event["payload"]
            head = chain
            if action == "CREATE":
                require(stage == "NEW" and payload == self.origin, "modified experiment specification")
                stage = "DRAFT"
            elif action == "FREEZE":
                require(stage == "DRAFT" and payload == self.origin, "invalid freeze or criteria")
                stage = "FROZEN"
            elif action == "REGISTER":
                require(stage == "FROZEN", "experiment not frozen or already closed")
                trial = Trial(**payload)
                require(trial.spec == spec.identity and spec.accepts(trial.arm, trial.family, trial.group)
                        and trial.identity not in trials, "duplicate or unplanned trial")
                trials[trial.identity] = trial
            elif action == "INGEST":
                require(stage == "FROZEN" and set(payload) == {"result", "signature"},
                        "experiment not frozen or invalid receipt")
                raw = payload["result"]
                authenticate(raw, payload["signature"], self.key)
                result = TrialResult(**raw)
                require(result.trial in trials and result.trial not in outcomes
                        and result.criteria == spec.criteria_hash and result.evaluator == spec.evaluator
                        and result.units == spec.budget_per_trial
                        and result == self.oracle.result(trials[result.trial]), "invalid, replayed or unregistered result")
                outcomes[result.trial] = raw
            elif action == "FINALIZE":
                require(stage == "FROZEN" and payload == canonical(summary(spec, trials, outcomes)),
                        "modified report or invalid finalization")
                stage, report = "CLOSED", payload
            else:
                raise ValueError("unknown lifecycle action")
        require(expected_head is None or expected_head == head, "experiment checkpoint mismatch")
        return head, stage, trials, outcomes, report

    def verify(self, expected_head):
        require(hexhash(expected_head), "experiment head pin required")
        return self._replay(self._entries(), expected_head)

    def append(self, action, payload=None):
        require(action in ("CREATE", "FREEZE", "REGISTER", "INGEST", "FINALIZE"), "invalid lifecycle action")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            entries = self._entries()
            head, _, trials, outcomes, _ = self._replay(entries)
            if action in ("CREATE", "FREEZE") and payload is None:
                payload = self.origin
            if action == "FINALIZE" and payload is None:
                payload = summary(self.spec, trials, outcomes)
            event = canonical({"action": action, "payload": payload})
            seq = len(entries) + 1
            chain = event_hash(seq, head, event)
            self._replay([*entries, (seq, head, event, chain)])
            self.db.execute("INSERT INTO lifecycle VALUES (?, ?, ?, ?)", (seq, head, json.dumps(event), chain))
            self.db.commit()
            return chain
        except BaseException:
            self.db.rollback()
            raise
