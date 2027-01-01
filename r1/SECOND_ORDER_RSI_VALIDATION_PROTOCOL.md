# Future scientific validation — not preregistered or executed

| Level | Evidence and controls | Sample size, budget and inference | Fail / independently repeat |
| --- | --- | --- | --- |
| 1 — Solver improvement | Frozen parent, unchanged evaluator and validated oracle, disjoint evaluation splits, unchanged regression suite and provenance | Power or precision for a prespecified practical effect using independent development-only group estimates; freeze paired seed/groups and per-solver resource limits; report effects and bounded CIs with multiplicity control | Invalid solution, unacceptable regression, missing trials or unstable improvement; independently reimplement or replay on fresh, separately controlled cases |
| 2 — Improver improvement | Compare parent/modified improvers, static and matched random, separate mutation/selection/hybrid controls and same initial solvers; evaluate downstream algorithms, not candidate-reported metrics | Plan enough independent family groups to detect meaningful gain per total compute; include failed trials, evaluator and search costs under identical budgets; correct planned comparisons and report family regression and heterogeneity | Mismatched compute, criteria drift, leakage, inaccessible comparator, or no durable downstream advantage; independent custody of evaluator and unseen families |
| 3 — Sustained second-order improvement | Lineage and actual higher-order mechanism changes across multiple preregistered generations, equivalent-edit/nonrecursive controls, hidden-assistance audit; confirm downstream gain on novel families and changed assumptions | Prospectively simulate power with lineage/family clustering, fix generation horizon, compute envelope, stopping and missingness; analyze group-clustered uncertainty, withheld families and per-generation regressions | Post-hoc scoring, confounded mechanism, isolated lucky gain, degradation, automation mistaken for causal benefit; unaffiliated fresh implementation with independent holdout, gate and evidence custody |

No real sample counts, significance, effect or operational ceiling asserted.
Stop for infra failure and preserve negative outcomes. Level 1 cannot establish
Level 2 or Level 3; one policy/configuration change cannot establish
sustained second-order RSI. Synthetic infrastructure is evidence of methods
only. Exact statistical choices and resource ceilings require separate,
authorized preregistration before final data are inspected.
