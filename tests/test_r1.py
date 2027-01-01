from dataclasses import asdict, replace
from pathlib import Path
import tempfile
import unittest

from cain_evol.adaptive import AdaptivePolicy, FixtureTrust, authenticated_records, reconstruct_adaptive, verify_selection
from cain_evol.composition import Catalog, Component, Node, compose, discover_linear
from cain_evol.contracts import digest, fingerprint
from cain_evol.evaluation import Fixture, mock_signed_result
from cain_evol.experiments import ExperimentLog, ExperimentOracle, ExperimentSpec, Trial, TrialResult
from cain_evol.governance import Permit, sign
from cain_evol.improvers import ARMS, ImproverSpec, MetaFixture, compare_improvers
from cain_evol.meta import Block
from cain_evol.registry import Registry
from cain_evol.research import Failure, FailureLog, open_linked_experiment, transfer_failure
from cain_evol.transfer import Domain, assess
from test_prototype import AUTH, EVAL, EXPIRES, ISSUED, NOW, ROLES, SOURCE, evaluator, proposal


def component(name, input_types, output, **kw):
    fields = dict(name=name, version="v1", input_types=input_types, output_type=output,
                  requires=(), ensures=(), dependencies=(), work=2, memory=3, complexity="linear",
                  provenance=digest(f"fixture provenance {name}"), semantic_id=digest(name),
                  domains=("toy",), failure_modes=("invalid-data",))
    return Component(**(fields | kw))


class CompositionTests(unittest.TestCase):
    def setUp(self):
        self.a = component("a", ("raw",), "vector", requires=(("ready", "yes"),),
                           ensures=(("ordered", "yes"),))
        self.b = component("b", ("vector",), "answer", requires=(("ordered", "yes"),),
                           dependencies=(self.a.identity,))
        self.catalog = Catalog((self.a, self.b))

    def run_case(self, c, **kw):
        args = dict(inputs=(("input", "raw"),),
                    steps=(Node("sort", self.a.identity, ("input",)), Node("answer", self.b.identity, ("sort",))),
                    output="answer", given=(("ready", "yes"),), domain="toy", budget=6, memory=9)
        return compose(c, c.identity, **(args | kw))

    def test_frozen_reconstruction_and_structure_not_performance(self):
        report = self.run_case(self.catalog)
        self.assertEqual(report["classification"], "NEW_COMPOSITION_STRUCTURE")
        self.assertEqual(report["work"], 6)
        self.assertEqual(report["performance"], "NOT_TESTED")
        self.assertEqual(report, self.run_case(Catalog((self.b, self.a))))
        self.assertEqual(self.run_case(self.catalog, prior_shapes=(report["shape"],))["classification"], "REUSED")

    def test_composition_rejections(self):
        for params, match in [({"inputs": (("input", "string"),)}, "type mismatch"),
                              ({"given": ()}, "precondition"),
                              ({"given": (("ready", "yes"), ("ordered", "no"))}, "postcondition"),
                              ({"budget": 5}, "budget exceeded"),
                              ({"steps": (Node("sort", self.a.identity, ("answer",)),
                                          Node("answer", self.b.identity, ("sort",)))}, "cyclic")]:
            with self.subTest(params=params), self.assertRaisesRegex(ValueError, match):
                self.run_case(self.catalog, **params)
        for action, message in [
            (lambda: Catalog((self.b,)), "missing dependency"),
            (lambda: Catalog((self.a, self.b), (("a:v1", "b:v1"),)), "cyclic"),
            (lambda: Catalog((self.a, replace(self.a, name="renamed"))), "duplicate"),
            (lambda: replace(self.a, provenance="claimed"), "provenance")]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                action()

    def test_bounded_discovery_builds_compatible_chain_without_running_it(self):
        args = dict(input_type="raw", goal="answer", given=(("ready", "yes"),),
                    domain="toy", budget=6, memory=9)
        report = discover_linear(self.catalog, self.catalog.identity, **args)
        self.assertEqual(report["attempted"], 2)
        self.assertEqual(len(report["structures"]), 1)
        self.assertEqual(report["structures"][0]["classification"], "NEW_COMPOSITION_STRUCTURE")
        self.assertEqual(report["performance"], "NOT_TESTED")
        cut = discover_linear(self.catalog, self.catalog.identity, max_attempts=1, **args)
        self.assertTrue(cut["cap_reached"])
        self.assertEqual(cut["structures"], [])

    def test_sibling_branch_cannot_supply_a_precondition(self):
        sibling = component("sibling", ("raw",), "vector", requires=(("ordered", "yes"),))
        merge = component("merge", ("vector", "vector"), "answer")
        catalog = Catalog((self.a, sibling, merge))
        with self.assertRaisesRegex(ValueError, "precondition"):
            self.run_case(catalog, steps=(Node("a-sort", self.a.identity, ("input",)),
                                          Node("b-use", sibling.identity, ("input",)),
                                          Node("merge", merge.identity, ("a-sort", "b-use"))),
                          output="merge", budget=20, memory=20)


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.reg = Registry(self.base / "registry.sqlite")
        self.addCleanup(self.reg.close)
        self.reg.seed("baseline", b"public opaque baseline")

    def add(self, payload, ev, raw):
        permit = Permit(f'nonce-{ev.config.evaluator}-{payload["candidate"]}', *ROLES,
                        payload["candidate"], payload["proposal_hash"], payload["source_hash"],
                        ev.config.identity, payload["family"], 4, ISSUED, EXPIRES)
        receipt, mac = mock_signed_result(ev, permit, EVAL)
        self.reg.record_mock(permit=permit, permit_mac=sign(asdict(permit), AUTH),
                             authorizer_key=AUTH, receipt=receipt, receipt_mac=mac, evaluator_key=EVAL,
                             evaluator=ev, now=NOW, roles=ROLES, opaque_bytes=raw)

    def archive_fixture(self):
        general = (900, 900, 750, 900, 900, 900, 900, 900, 900)
        candidate_rows = (("general", SOURCE, general),
                          ("zz-alias", b"same outcome, new source", general[:7] + (1000, 1000)),
                          ("specialist", b"resource specialist", (850, 900, 990, 950, 900, 900, 900, 900, 900)),
                          ("bad", b"poor generalizer", (900, 600, 900, 900, 900, 900, 900, 900, 900)))
        ps = [(proposal(name, source=raw), raw) for name, raw, _ in candidate_rows]
        self.reg.submit_batch(ps)
        trust = {}
        for ix, cost in enumerate((2, 3)):
            ev = evaluator([Fixture(fingerprint(raw), cost, score) for _, raw, score in candidate_rows], str(ix))
            trust[ev.config.identity] = FixtureTrust(ev, ROLES, AUTH, EVAL)
            for p, raw in ps:
                self.add(p, ev, raw)
        return self.reg.verify()[2], trust

    def test_archive_alias_specialist_and_unauthorized_selection(self):
        head, trusted = self.archive_fixture()
        view = reconstruct_adaptive(self.reg, head, trusted)
        self.assertIn("specialist", {r["candidate"] for c in view["cells"].values() for r in c["retained"]})
        self.assertEqual(view["excluded"]["zz-alias"], "BEHAVIORAL_ALIAS")
        self.assertEqual(view["excluded"]["bad"], "BELOW_FROZEN_THRESHOLD")
        verify_selection(view, self.reg, head, trusted)
        forged = view | {"selected": ["bad"]}
        forged["sha256"] = digest({k: v for k, v in forged.items() if k != "sha256"})
        with self.assertRaisesRegex(ValueError, "not authorized"):
            verify_selection(forged, self.reg, head, trusted)
        for pin, catalog, message in [(head, {}, "provenance"), (digest("bogus"), trusted, "checkpoint")]:
            with self.assertRaisesRegex(ValueError, message):
                authenticated_records(self.reg, pin, catalog)

    def test_conflicting_evaluation_records_and_batch_rollback(self):
        head, trusted = self.archive_fixture()
        with self.assertRaisesRegex(ValueError, "lineage"):
            self.reg.submit_batch(((proposal("extra", source=b"new"), b"new"),
                                   (proposal("forged", parent="nonexistent", source=b"more"), b"more")))
        self.reg.verify(head)
        wrong = evaluator([Fixture(fingerprint(SOURCE), 2, (999,) * 9)], "0")
        trusted[wrong.config.identity] = FixtureTrust(wrong, ROLES, AUTH, EVAL)
        # Reuse the pinned split name via the configuration but keep a unique evaluator identity.
        new = replace(wrong, config=replace(wrong.config, evaluator="alternative"))
        trusted[new.config.identity] = FixtureTrust(new, ROLES, AUTH, EVAL)
        self.add(proposal("general"), new, SOURCE)
        result = reconstruct_adaptive(self.reg, self.reg.verify()[2], trusted)
        self.assertEqual(result["excluded"]["general"], "CONFLICTING_BENCHMARK_EVIDENCE")

    def test_transfer_abstention_and_negative_deletion_detected(self):
        p = proposal()
        head = self.reg.submit(p, SOURCE)
        base = Domain("source", "graph", "nodes", "path", ("order", "reachability"),
                      (("monotone", "yes"),), (("order", "reachability"),), 20, 30, digest("source domain"))
        target = replace(base, name="target", invariants=("order", "reachability", "bound"))
        args = dict(candidate_hash=p["source_hash"], registry=self.reg, expected_head=head,
                    candidate=p["candidate"], requires=(("monotone", "yes"),), ensures=(),
                    necessary_edges=base.causal_edges, work=5, memory=6)
        self.assertEqual(assess(base, target, **args)["status"], "PLAUSIBLE_NOT_VERIFIED")
        missing = assess(base, replace(target, causal_edges=()), **args)
        self.assertEqual(missing["status"], "ABSTAIN_INSUFFICIENT_EVIDENCE")
        mismatch = assess(base, replace(target, facts=(("monotone", "no"),)), **args)
        self.assertEqual(mismatch["status"], "ABSTAIN_INCOMPATIBLE")
        self.assertEqual(mismatch["transfer_success"], "NOT_TESTED")
        log = FailureLog(self.base / "failures.sqlite")
        self.addCleanup(log.close)
        failure = transfer_failure(mismatch)
        checkpoint = log.append(failure)
        self.assertEqual(log.verify(checkpoint)[0]["hypothesis"]["disposition"], "HYPOTHESIS_ONLY")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            log.append(failure)
        log.db.execute("DELETE FROM failures")
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            log.verify(checkpoint)
        self.reg.verify(head)

    def experiment_fixture(self, failure=False):
        head, trust = self.archive_fixture()
        snapshot = reconstruct_adaptive(self.reg, head, trust)
        recs = self.reg.verify(head)[0]
        arms = tuple((a, recs[a]["proposal"]["proposal_hash"]) for a in snapshot["selected"])
        self.assertEqual(len(arms), 2)
        spec = ExperimentSpec("fixture", "Does a policy improve?", "Gain observed", "No gain",
                              arms, (1, 2), ("dev",), ("h1", "h2"), "fixture-eval",
                              digest("criteria"), snapshot["sha256"], head, 2, 16, 10)
        trials = tuple(Trial(spec.identity, a, f, g) for a, _ in spec.arms for f in spec.holdouts for g in spec.groups)
        rows = tuple(TrialResult(t.identity, spec.evaluator, spec.criteria_hash, 2,
                                 None if failure and i == 0 else (900 if i < 4 else 800),
                                 "FIXTURE_INFRASTRUCTURE_FAILURE" if failure and i == 0 else "")
                     for i, t in enumerate(trials))
        oracle = ExperimentOracle(spec.evaluator, rows)
        db = self.base / "experiment.sqlite"
        log = open_linked_experiment(db, plan=spec, oracle=oracle, evaluator_key=EVAL,
                                     archive=snapshot, archive_pin=snapshot["sha256"], registry=self.reg,
                                     trusted=trust, archive_policy=AdaptivePolicy(), improvers=())
        self.addCleanup(log.close)
        return log, spec, oracle, trials

    def test_frozen_experiment_lifecycle_and_adversarial_receipts(self):
        log, spec, oracle, trials = self.experiment_fixture()
        log.append("CREATE")
        with self.assertRaisesRegex(ValueError, "not frozen"):
            log.append("REGISTER", asdict(trials[0]))
        with self.assertRaisesRegex(ValueError, "freeze"):
            log.append("FREEZE", log.origin | {"spec": digest("changed")})
        log.append("FREEZE")
        for i, trial in enumerate(trials):
            log.append("REGISTER", asdict(trial))
            signed = oracle.issue(trial, EVAL)
            if i == 0:
                for field, changed in (("units", 1), ("score", 1000), ("evaluator", "other-evaluator")):
                    raw = signed["result"] | {field: changed}
                    with self.assertRaisesRegex(ValueError, "invalid, replayed"):
                        log.append("INGEST", {"result": raw, "signature": sign(raw, EVAL)})
            log.append("INGEST", signed)
            with self.assertRaisesRegex(ValueError, "replayed"):
                log.append("INGEST", signed)
        with self.assertRaisesRegex(ValueError, "modified report"):
            log.append("FINALIZE", {"disposition": "SUCCESS"})
        pin = log.append("FINALIZE")
        report = log.verify(pin)[4]
        self.assertEqual(report["disposition"], "MOCK_COMPLETE_NO_SCIENTIFIC_CLAIM")
        self.assertEqual(next(iter(report["comparisons"].values()))["mean"], -.1)
        changed = ExperimentLog(self.base / "experiment.sqlite", replace(spec, criteria_hash=digest("changed")),
                                oracle, EVAL)
        self.addCleanup(changed.close)
        with self.assertRaisesRegex(ValueError, "modified experiment specification"):
            changed.verify(pin)

    def test_missing_and_failed_trial_cannot_complete(self):
        log, _, oracle, trials = self.experiment_fixture(failure=True)
        log.append("CREATE")
        log.append("FREEZE")
        log.append("REGISTER", asdict(trials[0]))
        log.append("INGEST", oracle.issue(trials[0], EVAL))
        report = log.verify(log.append("FINALIZE"))[4]
        self.assertEqual(report["disposition"], "INCOMPLETE")
        self.assertEqual(report["failed_trial_ids"], [trials[0].identity])
        self.assertEqual(len(report["missing_trial_ids"]), 7)


class ImproverTests(unittest.TestCase):
    def test_configuration_vs_mechanism_and_resource_grid(self):
        parent = ImproverSpec("parent", "v1", "", digest("mechanism"), digest("provenance"),
                              "search", "proposal", "mutation", "selection", "archive",
                              "memory", "allocate", "stop", 10)
        mapping = {a: parent if a == "parent" else
                   replace(parent, name=a, parent=parent.identity if a == "modified" else "") for a in ARMS}
        specs = (parent, *(p for a, p in mapping.items() if a != "parent"))
        refs = {a: p.identity for a, p in mapping.items()}
        families, seeds = ("family-a", "family-b"), (1, 2)
        data = {a: tuple(MetaFixture(Block(f, s, 10, 10, 2, 500, 400 if s == 1 else 600,
                                          2, 1, 1, 1), 200) for f in families for s in seeds) for a in ARMS}
        args = dict(development=("dev",), holdouts=families, seeds=seeds)
        result = compare_improvers(specs, refs, data, **args)
        self.assertEqual(result["asserted_change"], "CONFIGURATION_OR_VERSION_ONLY")
        self.assertEqual(result["real_superiority"], "NOT_TESTED")
        self.assertEqual(result["arms"]["modified"]["regression_rate"], .5)
        self.assertGreater(result["arms"]["modified"]["seed_variance"], 0)
        b = replace(data["modified"][0].block, allocated=11, measured=11)
        data["modified"] = (MetaFixture(b, 200), *data["modified"][1:])
        with self.assertRaisesRegex(ValueError, "unmatched budget"):
            compare_improvers(specs, refs, data, **args)
