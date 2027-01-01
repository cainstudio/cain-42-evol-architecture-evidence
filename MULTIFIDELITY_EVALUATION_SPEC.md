# Multi-fidelity and inference

Stage order: static, synthetic, development, confirmation, sealed. A plan
specifies exact distinct seeds per stage, minimum seeds, equal per-seed
cost, nondecreasing fidelity budgets, a global cost cap, practical effect
floor and survivor cap. The mock scheduler admits only static, synthetic
and development observations. It keeps at most half of ranked challengers
per look (at least one only if it passes the practical floor). When none
qualify, later observations are forbidden. Missing, extra or underfunded
cells are rejected, not imputed. The baseline cost counts toward the cap.

Paired normalized differences use the declared pre-bounded metric. The
one-sided exact sign test tests positive sign frequency after excluding
ties; Holm adjusts the compared arms within each recorded stage. For
bounded mean differences, use a Hoeffding interval intersected with
`[-1, 1]`, with interval alpha apportioned over planned stage/arm looks.
The sign test does not test mean effect and Holm does not grant cross-look
confirmation. `dz` is missing if paired difference variance is zero.
Require independent randomized units for inferential interpretation;
correlated task rows or multiple outputs of one seed are not extra units.

All output says `DEVELOPMENT_ONLY`. The scheduler does not implement SPRT:
these toy observations do not justify an independent known-likelihood model.
A future sequential protocol needs a frozen data-generating model or valid
anytime evidence, simulation-calibrated error guarantees, an external
tamper-evident look registry, and an untouched confirmation stage. This
pure analysis API has no durable across-call evaluation ledger.
