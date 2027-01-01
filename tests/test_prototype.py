from dataclasses import asdict, replace
from pathlib import Path
import sqlite3
import tempfile
import unittest

from cain_evol.archive import dominates, reconstruct, verify_archive
from cain_evol.benchmarks import BenchmarkSpec
from cain_evol.contracts import EvaluationConfig, FAMILIES, Proposal, digest, fingerprint
from cain_evol.evaluation import Fixture, FixtureEvaluator, mock_signed_result
from cain_evol.governance import Permit, candidate_execution_allowed, sign
from cain_evol.meta import ARMS, Block, Improver, compare_mock
from cain_evol.registry import Registry
from cain_evol.scheduler import Schedule, Stage, evaluate_mock_schedule, holm

NOW = "2027-01-01T00:01:00Z"
ISSUED = "2027-01-01T00:00:30Z"
EXPIRES = "2027-01-01T00:30:00Z"
STAMP = "2027-01-01T00:00:00Z"
ROLES = ("fixture-proposer", "fixture-authorizer", "fixture-executor", "fixture-verifier")
AUTH = b"public unit-test authorizer fixture"
EVAL = b"public unit-test evaluator fixture"
DIFF = "--- a/algorithms/demo.py\n+++ b/algorithms/demo.py\n@@ -1 +1 @@\n-old\n+opaque\n"
SOURCE = b"opaque fixture identifier, not executable"


def proposal(candidate="candidate", parent="baseline", source=SOURCE, **overrides):
    data = dict(candidate=candidate, parent=parent, diff=DIFF, family=FAMILIES[0],
                intended_change="Compare two opaque fixtures", hypothesis="Illustrate the contract",
                estimated_units=2, dependencies=[], provenance="Synthetic test",
                generator="fixture", version="v1", timestamp=STAMP, source_hash=fingerprint(source))
    data.update(overrides)
    return data | {"proposal_hash": digest(data)}


def evaluator(fixtures, variant="v1"):
    table = tuple(fixtures)
    config = EvaluationConfig("fixture-evaluator-" + variant, digest([asdict(f) for f in table]),
                              digest("toy scorer"), digest("toy split " + variant), (FAMILIES[0],), 10)
    return FixtureEvaluator(config, table)


class ProposalTests(unittest.TestCase):
    def test_missing_provenance_and_untrusted_scores(self):
        with self.assertRaisesRegex(ValueError, "provenance"):
            Proposal.parse(proposal(provenance=""))
        with self.assertRaisesRegex(ValueError, "schema"):
            Proposal.parse(proposal(score=1000))

    def test_out_of_scope_diff_and_bad_hunks(self):
        for diff in (DIFF.replace("algorithms/demo.py", "algorithms/../evaluator.py"),
                     DIFF.replace("algorithms/demo.py", "tests/demo.py"),
                     DIFF.replace("@@ -1 +1", "@@ -1,2 +1"), DIFF + "unexpected\n",
                     DIFF.replace("opaque", "a\0b")):
            with self.subTest(diff=diff), self.assertRaises(ValueError):
                Proposal.parse(proposal(diff=diff))
        self.assertEqual(Proposal.parse(proposal()).payload(), proposal())

    def test_invalid_and_changed_hashes(self):
        with self.assertRaisesRegex(ValueError, "digest"):
            Proposal.parse(proposal(source_hash="not a hash"))
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            Proposal.parse(proposal() | {"hypothesis": "changed after hashing"})


class RegistryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "fixture.sqlite"
        self.reg = Registry(self.path)
        self.addCleanup(self.reg.close)
        self.reg.seed("baseline", b"public opaque baseline")
        self.ev = evaluator([Fixture(fingerprint(SOURCE), 2, (800,) * 9)])

    def permit(self, p, ev, nonce):
        return Permit(nonce, *ROLES, p["candidate"], p["proposal_hash"], p["source_hash"],
                      ev.config.identity, p["family"], 4, ISSUED, EXPIRES)

    def admission(self, p, ev, source=SOURCE, nonce="test-nonce", **changes):
        permit = changes.get("permit", self.permit(p, ev, nonce))
        receipt, receipt_mac = mock_signed_result(ev, permit, EVAL)
        args = dict(permit=permit, permit_mac=sign(asdict(permit), AUTH), authorizer_key=AUTH,
                    receipt=receipt, receipt_mac=receipt_mac, evaluator_key=EVAL, evaluator=ev,
                    now=NOW, roles=ROLES, opaque_bytes=source)
        self.reg.record_mock(**(args | changes))

    def test_lineage_duplicate_and_invalid_source_atomic(self):
        before = self.reg.verify()[2]
        for p, raw in ((proposal(parent="missing"), SOURCE), (proposal(), b"other")):
            with self.assertRaises(ValueError):
                self.reg.submit(p, raw)
        self.assertEqual(self.reg.verify()[2], before)
        head = self.reg.submit(proposal(), SOURCE)
        for p in (proposal("second"), proposal()):
            with self.assertRaisesRegex(ValueError, "duplicate"):
                self.reg.submit(p, SOURCE)
        self.assertEqual(self.reg.verify(head)[0]["candidate"]["parent"], "baseline")

    def test_authorization_requires_distinct_roles_and_scope(self):
        p = proposal()
        before = self.reg.submit(p, SOURCE)
        permit = self.permit(p, self.ev, "nonce")
        tests = [
            ({"permit": replace(permit, authorizer=ROLES[0])}, "roles"),
            ({"permit": replace(permit, verifier=ROLES[2])}, "roles"),
            ({"permit": replace(permit, family=FAMILIES[1])}, "scope"),
            ({"permit": replace(permit, evaluator_hash=digest("mutated"))}, "evaluator scope"),
            ({"permit": replace(permit, environment="REAL")}, "disabled"),
            ({"now": EXPIRES}, "expired"),
            ({"permit_mac": "a" * 64}, "signature"),
            ({"source": b"changed source"}, "source mismatch"),
        ]
        for changes, message in tests:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                self.admission(p, self.ev, **changes)
            self.reg.verify(before)
        self.admission(p, self.ev)
        with self.assertRaisesRegex(ValueError, "replayed"):
            self.admission(p, self.ev)
        with self.assertRaisesRegex(ValueError, "corrupt receipt or replay"):
            self.admission(p, self.ev, nonce="different")
        self.assertFalse(candidate_execution_allowed())

    def test_evaluator_config_receipt_tampering_and_mock_failures(self):
        self.reg.submit(proposal(), SOURCE)
        p = proposal()
        permit = self.permit(p, self.ev, "nonce")
        receipt, mac = mock_signed_result(self.ev, permit, EVAL)
        forged = replace(receipt, scores=(1000,) * 9)
        with self.assertRaisesRegex(ValueError, "signature"):
            self.admission(p, self.ev, receipt=forged, receipt_mac=mac)
        with self.assertRaisesRegex(ValueError, "frozen synthetic oracle"):
            self.admission(p, self.ev, receipt=forged, receipt_mac=sign(asdict(forged), EVAL))
        with self.assertRaisesRegex(ValueError, "frozen benchmark"):
            replace(self.ev, fixtures=())
        negative = evaluator([Fixture(fingerprint(SOURCE), 2, (600,) * 9, "REGRESSION")])
        self.admission(p, negative, nonce="negative")
        self.admission(p, self.ev, nonce="positive")
        candidate = self.reg.verify()[0]["candidate"]
        self.assertEqual(candidate["status"], "MOCK_REJECTED")
        self.assertEqual(candidate["rejections"], ["REGRESSION"])
        self.assertEqual(len(candidate["evaluations"]), 2)

    def test_archive_retains_diversity_and_recovers(self):
        other = b"second non-executable input"
        a, b = proposal(), proposal(candidate="other", source=other)
        self.reg.submit(a, SOURCE)
        self.reg.submit(b, other)
        scores_a = (900,) * 9
        scores_b = (800, 900, 500, 900, 900, 900, 900, 900, 900)
        self.assertTrue(dominates(scores_a, scores_b))
        self.assertFalse(dominates(scores_a, scores_a))
        for attempt, cost in enumerate((2, 3)):
            ev = evaluator([Fixture(fingerprint(SOURCE), cost, scores_a),
                            Fixture(fingerprint(other), cost, scores_b)], str(attempt))
            self.admission(a, ev, nonce=f"attempt-a-{attempt}")
            self.admission(b, ev, source=other, nonce=f"attempt-b-{attempt}")
            if attempt == 0:
                self.assertFalse(reconstruct(self.reg, self.reg.verify()[2])["cells"])
        head = self.reg.verify()[2]
        archive = reconstruct(self.reg, head)
        self.assertEqual(len(archive["cells"]), 2)
        verify_archive(archive, self.reg, head)
        with self.assertRaisesRegex(ValueError, "corrupted"):
            verify_archive(archive | {"cells": {}}, self.reg, head)
        self.assertEqual(reconstruct(self.reg, head), archive)

    def test_uncommitted_writer_and_corrupted_log(self):
        head = self.reg.submit(proposal(), SOURCE)
        writer = sqlite3.connect(self.path, isolation_level=None)
        writer.execute("BEGIN IMMEDIATE")
        writer.execute("DELETE FROM log WHERE seq=2")
        writer.close()
        self.reg.verify(head)
        self.reg.db.execute("UPDATE log SET previous=? WHERE seq=2", ("0" * 64,))
        with self.assertRaisesRegex(ValueError, "corrupt registry"):
            self.reg.verify(head)


class AnalysisTests(unittest.TestCase):
    def test_benchmark_metadata_rejects_overlapping_split_identity(self):
        spec = BenchmarkSpec(FAMILIES[0], "https://example.invalid/source/benchmark", "a" * 40,
                             "Apache-2.0", "fixture-v1", digest("oracle"), digest("dev"),
                             digest("holdout"), "Possible near-duplicate cases", 40, (digest("base"),),
                             "Synthetic documentation, not an execution recipe")
        with self.assertRaisesRegex(ValueError, "benchmark definition"):
            replace(spec, holdout_hash=spec.development_hash)

    def test_halving_precommitted_budget_and_multiplicity(self):
        steps = (Stage("synthetic", (1, 2, 3, 4), 1, 2), Stage("development", (5, 6, 7, 8), 2, 1))
        plan = Schedule(steps, 28, 4, 0.05)
        values = {"synthetic": {a: {s: (x, 1) for s in steps[0].seeds}
                                for a, x in (("base", 200), ("strong", 800), ("weak", 100))},
                  "development": {a: {s: (x, 2) for s in steps[1].seeds}
                                  for a, x in (("base", 300), ("strong", 700))}}
        out = evaluate_mock_schedule(plan, "base", ("strong", "weak"), values)
        self.assertEqual(out[0]["rejected"], ["weak"])
        self.assertEqual(out[1]["spent"], 28)
        self.assertEqual(out[1]["claim"], "DEVELOPMENT_ONLY")
        self.assertEqual(holm({"a": .03, "b": .04}), {"a": .06, "b": .06})
        with self.assertRaisesRegex(ValueError, "total budget"):
            evaluate_mock_schedule(replace(plan, maximum_units=27), "base", ("strong", "weak"), values)
        values["synthetic"]["strong"][1] = (800, 2)
        with self.assertRaisesRegex(ValueError, "compute not matched"):
            evaluate_mock_schedule(plan, "base", ("strong", "weak"), values)

    def test_missing_observations_and_final_look_blocked(self):
        plan = Schedule((Stage("synthetic", (1, 2), 1, 1),), 4, 2, .1)
        data = {"synthetic": {"base": {1: (50, 1), 2: (50, 1)}, "bad": {1: (50, 1)}}}
        with self.assertRaisesRegex(ValueError, "seed"):
            evaluate_mock_schedule(plan, "base", ("bad",), data)
        data["synthetic"]["bad"][2] = (2000, 1)
        with self.assertRaisesRegex(ValueError, "bounded outcome"):
            evaluate_mock_schedule(plan, "base", ("bad",), data)
        data["synthetic"]["bad"][2] = (50, 1)
        stages = (*plan.stages, Stage("development", (3, 4), 2, 1))
        self.assertEqual(len(evaluate_mock_schedule(replace(plan, stages=stages), "base", ("bad",), data)), 1)
        final = replace(plan, stages=(Stage("sealed", (1, 2), 1, 1),))
        with self.assertRaisesRegex(ValueError, "unavailable"):
            evaluate_mock_schedule(final, "base", ("bad",), {})

    def test_meta_matched_compute_no_claim_and_negative_preserved(self):
        systems = tuple(Improver(a, a + "-v1", digest(a), digest(a + "-mechanism")) for a in ARMS)
        families, seeds = ("heldout-A", "heldout-B"), (1, 2)
        rows = {a: tuple(Block(f, s, 10, 10, 3, 500, 400 if s == 1 else 600, 5, 2, 1, 1)
                         for f in families for s in seeds) for a in ARMS}
        report = compare_mock(systems, rows, families, ("dev",), seeds)
        self.assertEqual(report["scientific_claim"], "NOT_TESTED")
        self.assertEqual(report["arms"]["modified"]["regressions"], 2)
        self.assertEqual(report["arms"]["modified"]["improvement_per_unit"], 0)
        rows["modified"] = (replace(rows["modified"][0], measured=11, allocated=11), *rows["modified"][1:])
        with self.assertRaisesRegex(ValueError, "mismatched starting point or compute"):
            compare_mock(systems, rows, families, ("dev",), seeds)
