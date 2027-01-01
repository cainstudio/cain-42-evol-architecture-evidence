# Quality-diversity archive

The archive consumes the registry at a pinned head, not candidate-reported
scores. Eligibility requires at least two distinct fixture table digests,
no negative receipt, and both correctness and generalization at least
700/1000 after taking the minimum across admitted receipts. Fixture table
diversity is not experimental independence.

Cells use problem family and 250-point bins for efficiency and diversity
scores. Nine normalized benefit metrics include compute, memory and
complexity as *higher-is-better* scores, not raw cost. Per cell, remove
dominated vectors, then trim by lexicographic weakest-dimension priority and
stable ID. Distinct cells survive even when one candidate dominates across
cells. Exact duplicate sources never enter the registry. Eviction is from
the projection only; accepted/rejected historical records remain intact.

The snapshot contains its policy width, pinned registry head, cells and
digest. Verify or rebuild it deterministically. The bounded Pareto algorithm
is quadratic per cell and not intended for production-scale populations.
