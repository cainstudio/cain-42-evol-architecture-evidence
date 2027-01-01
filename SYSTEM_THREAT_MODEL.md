# Threat model and observed boundary

Treat generators, proposal metadata, source bytes, alleged scores, cached
archive snapshots and external result claims as untrusted. Protect evaluator
criteria, holdout data, admission state, budget and negative history from
candidate influence. A textual path allowlist is not a sandbox or proof of
benign semantics. Future applications must reject symlinks, verify the applied
tree and check semantics in independently qualified isolation.

| Threat | Local control | Limit |
| --- | --- | --- |
| Path escape, ambiguous diff, metadata injection | Strict fields, normalized scoped paths, hunk counts, digest locks | No syntax analysis, patch application or behavior checks |
| Score forgery or changed evaluation | Verify fixture signature and compare to the frozen oracle | Mock fixture keys are deliberately public; a process controlling the oracle or key input is trusted |
| Confused deputy, role collision, replay, budget change | Explicit role tuple, four distinct IDs, expiry, scoped mock signatures, DB transaction | Fixture trust only, no authentic identities, clock, distributed nonce service or secure keys |
| Receipt/ledger alteration, truncation, corrupted archive | Event chain, expected head pin, recomputation | A DB owner can rewrite history without an external head pin. Registry does not verify production attestations |
| Winner selection, overfit, hidden regression | Frozen stages, matched costs, full diagnostics, negative history preserved | Separate analytical calls cannot prove empirical independence or prevent repeated unpublished experiments |
| Running untrusted code | No execution or loading API; `candidate_execution_allowed()` always false | Not OS containment; malicious outside callers are beyond prototype control |

Observed read-only host metadata: Ubuntu 26.04.1 LTS, kernel
`7.0.0-48-generic` x86_64, Python 3.14.4. The observer was UID/GID 0 with
`CapEff=000001ffffffffff`, `NoNewPrivs=0`, and `Seccomp=0`.
The cgroup filesystem type is `cgroup2fs`, with `cpuset cpu io memory
hugetlb pids rdma misc dmem` listed. User/net/PID/mount namespace links
exist; `max_user_namespaces=50794`, `unprivileged_userns_clone=1`. Landlock
appears in the active LSM list. `/dev/kvm` was absent in this view. Process
and descriptor soft limits were 50,794 and 524,288; CPU/address-space
soft limits were unlimited.

These are interface observations, **not** an exercise of namespace creation,
cgroup delegation, seccomp filter installation, Landlock restrictions, KVM,
network policy, worker/evaluator privilege separation, or teardown. No new
kernel enforcement was tested for D8-PRE. The only applied persistence
mechanism is SQLite's ordinary filesystem-backed transactional behavior.
Physical/VM isolation is unverified. D6 qualification remains blocked.
