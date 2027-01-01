# Automated experiment design and frozen lifecycle

`ExperimentSpec` validates exact question, hypothesis, null, ordered frozen
arms (the first is baseline), seed groups, development/holdout separation,
bounded score criteria, evaluator, resource allocation, exclusions, procedure,
archive and registry pins. It is an inspectable planner input, not autonomous
selection of a scientifically suitable design. The oracle is separately pinned
at creation and freeze; score ingestion requires an exact signed fixture.
In `open_linked_experiment`, rebuild selection from authenticated registry
evidence and require each arm to match an eligible proposal or pinned improver.

Lifecycle: create → freeze → register exact trial grid cells → ingest verified
receipts → finalize once → check externally recorded head. Every event is
transactional and hash-linked. Replay rechecks the oracle and recomputes
terminal reports. Missing or failed cells end `INCOMPLETE`, even if others
look favorable; no post-hoc exclusion improves the report.

The terminal mock report pairs whole seed groups over the frozen family
panel. It includes bounded Hoeffding intervals, sign tests with Holm
adjustment, mean/delta and family regression diagnostics. Narrow intervals
require appropriate independent groups in a future experiment; deterministic
toy numbers establish none. No mock result is a scientific success.
