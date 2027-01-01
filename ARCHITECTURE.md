# CAIN-EVOL D8-PRE

This prototype tests governed **data flow**, not candidate execution or RSI.
It has no generator client, code loader, patch applier, runner, host gate
override, benchmark download, or live integration.

| Layer | Implementation | Boundary |
| --- | --- | --- |
| Proposal | `cain_evol/contracts.py` | Untrusted structured data and bounded diff text only |
| Registry / evidence ledger | `cain_evol/registry.py` | Append-only events, authenticated synthetic admission, durable nonce consumption |
| Evaluator | `cain_evol/evaluation.py` | Separate contract and immutable fixture table; not a separate OS process or system |
| Quality diversity | `cain_evol/archive.py` | Deterministic derived view from a pinned ledger head |
| Multi-fidelity | `cain_evol/scheduler.py` | Static/synthetic/development fixture inputs only |
| Meta-evaluation | `cain_evol/meta.py` | Matched toy evidence summaries; no causal result |
| Governance | `cain_evol/governance.py`, `integrations.py` | Mock authentication and adapter types; no external clients |
| Benchmark roles | `cain_evol/benchmarks.py` | Metadata only, no data access |

Flow: parse proposal → compare expected source hash to passed opaque bytes →
append lineage → independently form a fixture result → verify scope, signatures
and receipt → commit result and nonce atomically → reconstruct the archive from a
pinned head. Scheduler and meta-analysis accept synthetic observations in
separate analysis APIs; their outputs cannot grant admission or authorization.

The 30-day plan is prospective, not a historical execution log:

| Days | Milestone | Boundary at this snapshot |
| --- | --- | --- |
| 1–5 | Contracts, threat model, starting inventory | Prototype artifacts delivered |
| 6–10 | Registry, lineage and quality-diversity projection | Synthetic fixtures only |
| 11–15 | Fixed-look analysis, budget accounting, receipt validation | No confirmation/sealed evaluation |
| 16–20 | Matched improver comparisons | No real improver or unseen benchmark acquired |
| 21–25 | Mock adversarial tests and evidentiary review | No operational integration or trust root |
| 26–30 | Freeze, independent verification, gate recommendation | Local verification done; independent operator pending |

Run `PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/verify.py`. No packages beyond
the Python standard library are required.
