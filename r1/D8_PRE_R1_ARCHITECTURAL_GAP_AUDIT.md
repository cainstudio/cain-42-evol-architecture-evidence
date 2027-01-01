# Frozen D8-PRE architectural gap audit

Baseline `daa7311d4a72f081e515d5a2b3de4a02008e7484`: clean, no remote,
26 SHA-256 payload matches and 12 tests passed in both original and clone.
The base inventory includes the manifest itself separately. D8-PRE passed
A1–A7, A9–A29 and marked A8/A30 PARTIAL; those are fixture-scoped results.

| Existing locus | Verified behavior | Missing / consequence | Increment and acceptance |
| --- | --- | --- | --- |
| `contracts.py:Proposal.parse, validate_diff`; `benchmarks.py:BenchmarkSpec` | Inert scoped patches, source and benchmark metadata validation | No inspectable semantics or composition; benchmark schema cannot prove rights or isolation | Versioned typed graph, frozen components, static pre/post, provenance and bounded resource tests; do not introduce a patch runner |
| `registry.py:Registry._append, record_mock, replay` | Durable nonce consumption, parent identity, retained rejection, pinned head | Full replay twice per append; no scalable transaction for a batch; replay validates stored linkage but not separately supplied signing trust | Share legacy replay rules with atomic batch admission; check externally pinned head and rerun mock authorization/receipt validation from trusted catalogs |
| `evaluation.py:FixtureEvaluator.result, verify_result`; `governance.py:Permit.check` | Signed mock output must equal fixture oracle; same-role, nonce, scope, expiry and source substitutions rejected | Linear fixture search; old receipts have no external evaluator catalog at read time | Index immutable oracle rows and independently validate using caller-pinned fixture identities and keys |
| `archive.py:reconstruct, dominates` | Pareto projection, at least two fixture tables, fixed widths, digest validation | Fixed retention ignores crowding, behavioral aliases and root-derived lineages; simple projection trusts replayed score shape | Retain legacy projection, add authenticated descriptor and adaptive specialty/crowding policy with poisoning tests |
| `scheduler.py:evaluate_mock_schedule, paired, holm` | Matched budgets, registered stage seeds, fixed-look development reports | No durable frozen lifecycle/declared missing trials, no terminal evidence chain; no production SPRT or confirmation | Journal synthetic plan, commitments, registrations, receipts and terminal statistical disposition; no final candidate dispatch |
| `meta.py:Improver, Block, compare_mock` | Balanced seven-arm fixture grid, matched compute and initial score | No versioned strategy/configuration distinction or seed variance and memory reporting | Extend rather than replace baseline metrics; freeze candidate specs and add linked synthetic cost/memory audit |
| `integrations.py:*Adapter`; `scripts/verify.py:main`; `tests/test_prototype.py` | Mock controls and 12 verified synthetic tests; exact local manifest | No operational auth, environment or witness; no failure-to-hypothesis or transfer ledger | Local governance adapters only; append inspectable failure and diagnostic hypotheses; no trust upgrade |

Separate execution dependencies: D2-A7/D3-A13 dispositions, D4/D5 closure,
D6 independently qualified host, D7-R1 incomplete recovery and eligibility,
frozen external benchmarks, independent evidence custody, and explicit owner
authorization. None is resolved by these engineering additions.
