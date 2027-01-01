# Disconnected integration adapters

| System | Future interface responsibility |
| --- | --- |
| MCPGate | Scoped policy decision and denial before any dispatch |
| FALSEWORK | Policy/evidence schema and return-path checks |
| PROOFLOOP | Hash-bound decision and receipt evidence chain |
| Governed Memory | Read-only, scoped references to approved evidence only |
| Quorum Audit | Independent qualification, role and scope attestations |
| Flight Recorder | Durable append-only run and failure receipts |
| ClawX | Scope-bound evidence preservation and export verification |

`integrations.py` defines policy, evidence, and verification adapter
protocols; none is operationally connected or externally tested.
Future integrations must validate identity chains, pin signing roots and
schema versions, verify host attestations, deny on outages, and never grant a
proposer write access to scoring, holdouts or execution policy.

The fixture gate validates HMACs with distinct test-only keys and an
out-of-band role tuple. Its permit covers candidate/proposal/source,
evaluator, benchmark family, budget, timeline, mode and nonce. The fixture
evaluator is a separate logical identity from the four operational role
IDs. The registry independently checks that the submitted receipt exactly
matches its configured fixture oracle; mock signatures are not real
authentication. No secrets or live credentials are shipped.
