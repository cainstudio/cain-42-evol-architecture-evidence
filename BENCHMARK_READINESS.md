# Future benchmark readiness

| Family | Candidate subjects, not acquired benchmarks |
| --- | --- |
| Algorithms and optimization | Max-Cut, SAT, graph optimization, packing, scheduling, numerical optimization |
| Software engineering | Repair, refactoring, test generation, dependency reduction, performance and correctness preservation |
| Systems and kernels | CPU algorithms, numerical kernels, memory/resource use and data structures |
| Security and governance | Defensive policy, receipt verification, fail-closed authorization and provenance integrity |

`BenchmarkSpec` requires a repository locator, exact commit, license ID,
dataset version, oracle and split digests, contamination notes, budget,
baseline fingerprints and reproduction notes. It is metadata validation,
not verification of actual source, rights or split independence. Require
external authorship and documented rights, independently validate oracle
correctness (including feasibility), validate allowed resource accounting,
and obtain evaluator-controlled holdouts before any real study.

No external benchmark, code or holdout was downloaded, altered or executed.
D5's rejected Max-Cut oracle is not approved for reuse. Defensive security
fixtures do not develop exploits or enable an offensive testing workflow.
