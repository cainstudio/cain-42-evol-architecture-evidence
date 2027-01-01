# Meta-optimization

`ImproverSpec` binds version, parent, provenance, asserted mechanism digest,
budget and search/proposal/mutation/selection/archive/memory/allocation/stop
policies. A registry snapshot rejects duplicate releases and unresolved
parents. The modified arm must descend from the named frozen parent.

Seven arms: static, compute-matched random, parent, modified, mutation
alternative, selection alternative and adaptive hybrid. `compare_improvers`
requires a complete disjoint synthetic family/seed grid, identical starting
score per block, and exact matched end-to-end units including evaluation.
Primary: reported normalized downstream solver gain per measured unit.
Report yield, acceptance/regression rates, family/seed detail, variance,
transfer, retained diversity, acceptance per unit, peak memory and evaluation
cost. `MECHANISM_DIGEST_CHANGED` means an asserted identity changed, not that
the improver worked, nor that any policy generated the change. Direct meta
fixtures are analyst-supplied mock observations; they are not authenticated
empirical telemetry. Use the separately signed experiment lifecycle for
registry-linked result evidence. Real superiority is `NOT_TESTED`.
