# Declarative algorithm representation

`composition.Component` identifies an atomic operation or reusable abstraction
by release and canonical SHA-256. It declares an ordered typed input tuple,
output type, predicates of the form `(name, value)`, dependency pins,
complexity label, additive resource bounds, applicable domains, expected
failures and provenance/semantic digests. Digests bind assertions; they do
not prove their truth. Inputs can repeat a type; node identifiers cannot.
A catalog pins release bindings and rejects duplicate releases and declared
semantic aliases. New releases that assert changed semantics use new IDs.

Graph preconditions must come from declared inputs or actual data ancestors;
unrelated branches cannot satisfy them. Contradictory effects are rejected
conservatively rather than modeled as state replacement. Linked dependencies
are packaging/applicability and resource commitments, not hidden operations
that can supply graph facts. Work and memory sum conservatively across nodes
and dependency closures (shared work can be overcounted). This is not an
execution language, compiler, or proof of semantic equivalence.
