# Improver-versus-improver protocol

Seven configured arms are required: parent, modified, static, random,
alternative mutation, alternative archive selection, and alternative failure
diagnosis. Arm and mechanism digests record identities but do not prove
which mechanism changed. Require identical initial solver score and matched
allocated/measured end-to-end units for every family/seed block. Include
evaluation units inside the total; exclude no unsuccessful attempts.

Primary quantity: evaluator-verified normalized downstream gain per
end-to-end unit, `(after - before) / (1000 * measured)`, macro-averaged over
the frozen balanced family/seed grid. The toy report preserves per-family
and per-seed values, regressions, accepted/proposed counts, transfers,
diversity and evaluation costs. There is no real evaluator receipt model for
these aggregates, no operational estimator of compute across hosts, and no
scientific result (`NOT_TESTED`).

Changing only a solver, changing how a search picks candidates, improving
the procedure that yields improved solvers, and improving the mechanism that
improves that procedure are different phenomena. Causal evaluation needs
matched frozen arms, independent scoring, equivalent-edit controls,
unseen families, and a preregistered next-generation persistence test.
