# Synthetic performance and scalability

This is local record-processing throughput, not benchmark performance or
candidate execution. The host reported six logical Intel Xeon (Skylake,
IBRS) CPUs, ~15.1 GiB RAM and ~43 GiB free workspace storage before the
run. Sequential, single-process scale invocations used Linux
7.0.0-48-generic x86_64, Python 3.14.4, and SQLite 3.46.1. SQLite files
were temporary, on the local workspace filesystem with normal full
synchronous commits. No host qualification was performed.

Each fixture candidate carries inert bytes, a proposal and two mock evaluator
receipts. One timed proposal batch includes all but the last candidate;
one timed receipt batch admits both receipts for those candidates. One
incremental timed operation adds the last candidate and its two receipts.
The last candidate is then included in the full pinned projection and
reconstruction. Timings are seconds; peak RSS is per process, not archive
memory alone. Only one run at each scale was recorded.

Raw measured receipts: [100](evidence/scale-100.json),
[1,000](evidence/scale-1000.json), [10,000](evidence/scale-10000.json),
[100,000](evidence/scale-100000.json). Reproduce a size independently:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/benchmark_r1.py 10000
```

| Candidates | Proposal batch | Mock admission batch | Incremental ingestion | Duplicate rejection | Evidence verification | Projection | Full reconstruction | Peak RSS (MiB) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 0.039 | 0.165 | 0.080 | 0.035 | 0.111 | 0.005 | 0.117 | 25.4 |
| 1,000 | 0.380 | 1.791 | 0.763 | 0.374 | 1.104 | 0.098 | 1.230 | 41.3 |
| 10,000 | 3.849 | 17.110 | 7.693 | 3.823 | 11.082 | 1.637 | 12.936 | 184.7 |
| 100,000 | 39.985 | 175.716 | 79.053 | 39.574 | 111.501 | 16.574 | 130.348 | 1,617.6 |

At 100,000 candidates, the 300,001 registry events occupied a 513.4 MiB
SQLite file; the archive retained 48 entries across six cells. The separate
10,000-lookup and 10,000-comparison measurements were 0.004 s and 0.102 s.

The verified map lookup metric includes 10,000 in-memory lookups after
full evidence verification; it is not a database point query. The Pareto
microbenchmark isolates 10,000 comparisons from archive reconstruction.
Admission metrics include all respective transaction validation checks but
no candidate execution. Duplicate rejection measures a full pinned-state
read before error; archive insertion has no separate storage engine because
the archive is a deterministic projection, so the incremental metric is
proposal and receipt insertion only.

The expected bottlenecks are full signed receipt replay, hash/JSON
materialization and SQLite rewriting on ordinary append; Pareto maintenance
can be quadratic within a cell on large nondominated populations. Batching
shares one replay across an atomic transaction, not across independent
ingestion sessions. Future work: externally anchored transactional
checkpoints, indexed persisted proposal/nonce views, incremental per-cell
frontiers, and independent profiling with adversarial nondominated or
high-collision distributions. Do not extrapolate synthetic metrics to real
solver budgets or make CI/independent performance claims.
