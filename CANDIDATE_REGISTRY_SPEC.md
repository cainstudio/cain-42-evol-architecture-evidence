# Candidate registry

The first event seeds one opaque baseline. Each later proposal has a unique
candidate ID, unique source digest and already-present parent. Submission
checks the source and proposal hashes. Estimates, generator provenance and
lineage stay in the committed proposal event. An evaluation stores the scoped
mock permit, signature, admitted time, result, receipt digest and result
signature as separate immutable history. A candidate rejected in any receipt
stays `MOCK_REJECTED`; later positive results do not erase failures.

Each append uses a SQLite `BEGIN IMMEDIATE` transaction and validates state
before writing. The same transaction consumes the permit nonce by persisting
it in the evaluation event. Duplicate receipts against the same evaluator
configuration are rejected even with a new nonce. Recovery replays ordered
sequence, chain links and candidate semantics. A valid older prefix is
detectable using a known expected head; independent head anchoring is
required outside the prototype. No receipts confer real reproducibility.
