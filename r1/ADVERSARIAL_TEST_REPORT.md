# Adversarial verification

The suite contains 12 inherited tests and 10 R1 tests. The R1 cases cover
valid/frozen compositions, bounded discovery, invalid type, unresolved
dependency, bad precondition, contradictory effect, cycle, duplicate
abstraction, provenance and resource limits; adaptive archive evidence,
aliases, role and head pins, selection tampering, conflict quarantine and
rollback; structurally plausible and incompatible transfer; negative-history
deletion; frozen and incomplete experiment outcomes; and improver budget
matching. The inherited tests cover forged metadata, candidate score spoofing,
source substitution, expiry, replay, self-authorization and receipt integrity.

Specific rejections exercised include:

| Attack or defect | Fixture |
| --- | --- |
| Fake provenance, untrusted score fields, unauthorized diff, byte substitution | `ProposalTests`, `RegistryTests` |
| Self-authorization, replayed nonce, wrong scope/evaluator/budget, expired or forged permit | `RegistryTests.test_authorization_requires_distinct_roles_and_scope` |
| Fake novelty by renaming source or inflating unrelated scores, wrong pinned head, missing evaluator catalog, tampered selected IDs | `WorkspaceTests.test_archive_alias_specialist_and_unauthorized_selection` |
| Conflicting signed outcomes for one split, parent forgery and atomic batch rollback | `WorkspaceTests.test_conflicting_evaluation_records_and_batch_rollback` |
| Changed plan, re-signed false outcome or budget, evaluator substitution, duplicate receipt, report manipulation | `WorkspaceTests.test_frozen_experiment_lifecycle_and_adversarial_receipts` |
| Missing and negative evidence, compatibility false positive, deleted evidence | `test_missing_and_failed_trial_cannot_complete`, `test_transfer_abstention_and_negative_deletion_detected` |
| Matched-grid resource manipulation and negative aggregate hiding | `ImproverTests` |

This is design verification using inert records, not a security certification
or a test of operating-system isolation. Authorization fixtures use deliberately
public test keys, never private credentials. A coordinated rewrite remains
detectable only if the verifier retained the independent checkpoint.
