# Governance integration status

Local integrations tested with mock records: proposal → registry → frozen
fixture/oracle with role-scoped mock signatures → authenticated adaptive
selection → immutable experiment arms → result journal. The failure ledger
binds source evidence and generates inspectable hypotheses. Trusted pins and
fixture signing roots are supplied by the test/operator, not by the proposal;
the deliberately public fixture keys provide no real identity security.

No operational MCPGate, ClawX, PROOFLOOP, FALSEWORK, Quorum Audit, Flight
Recorder or Governed Memory connections were added. Existing adapter types
remain contracts only. Separate identities, scoped nonces, time and budget
checks protect mock admissions; no host qualification verifier or real
authorization/dispatch path exists. Synthetic scores and custody remain
local; a privileged operator can rewrite an unpinned store.
