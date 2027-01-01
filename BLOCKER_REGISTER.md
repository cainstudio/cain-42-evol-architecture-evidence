# Blocker register

| Dependency | Status | Consequence |
| --- | --- | --- |
| D2-A7 | PARTIAL | Dedicated UID/GID and network isolation not independently demonstrated. |
| D3-A13 | PARTIAL | Physical/VM holdout separation not verified. |
| D4 | BLOCKED | Worker and revocation gateway qualification incomplete; no candidate run authorized. |
| D5 | BLOCKED | Six of eleven mandatory gates passed; candidate execution not authorized. |
| D6 | BLOCKED | Qualification not complete; the 21 drafts are not a provisioned host. |
| D7-R1 | BLOCKED | Frozen reconciliation package passed locally; recovery, publication eligibility and independent verification remain incomplete. No R1 evidence used as prototype input. |
| D8/D9 | BLOCKED | The frozen D8 package stays blocked. This separate directive authorizes neither D8 implementation nor D9. |
| Governance integrations | NOT TESTED | No operational auth, signing authorities, host attestation or external storage. |
| Real benchmarks and final scoring | NOT TESTED | No candidate, benchmark, confirmation or holdout execution. |
| Independent Class E / sustained second-order RSI | NOT ESTABLISHED | No fresh-holdout independent scientific result; no long-run causal result. |

Frozen D8 verifier ran before implementation, checking D1–D7, D230 and D231
pins and recorded D6/D231 untracked snapshots. D7-R1's local commit
`f9546ab6703c1611fd894f58d189fef68fa7a5c3` verified as `BLOCKED`, with
no publication queue. D8-PRE was initialized as an empty disjoint repository;
no frozen evidence content was copied.
