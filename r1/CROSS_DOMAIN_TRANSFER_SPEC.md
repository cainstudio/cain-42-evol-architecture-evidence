# Cross-domain transfer

`transfer.Domain` records representation, typed interface, invariants,
facts, causal edges, provenance and resource limits. An assessment binds the
source candidate to a pinned registry head without modifying the candidate.
Its basis includes Jaccard invariant overlap, required dependency coverage,
type/representation equality, preconditions, postcondition consistency
and target resource limits, rather than domain-name equality.

Explicit conflict causes `ABSTAIN_INCOMPATIBLE`; missing causal/fact evidence
or weak overlap causes `ABSTAIN_INSUFFICIENT_EVIDENCE`. A plausible result
is only `PLAUSIBLE_NOT_VERIFIED`. Declared dependencies and facts are not
empirically demonstrated mechanisms; no true transfer evaluated. Failed
assessments can be preserved in a pinned failure log by digest and do not
overwrite source evidence or advance the candidate.
