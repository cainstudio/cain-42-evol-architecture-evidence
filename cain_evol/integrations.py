"""Disconnected evidence adapters; intentionally no clients or network I/O."""
from typing import Protocol


class PolicyAdapter(Protocol):
    """Future MCPGate/FALSEWORK scope decisions; caller must verify attestations."""
    def assess(self, proposal_hash: str, scope_hash: str) -> str: ...


class EvidenceAdapter(Protocol):
    """Future PROOFLOOP, Flight Recorder, ClawX and Governed Memory receipt storage."""
    def append(self, event_hash: str, previous_hash: str, receipt_hash: str) -> str: ...


class VerificationAdapter(Protocol):
    """Future Quorum Audit independent, scope-bound attestation interface."""
    def attest(self, registry_head: str, evaluator_hash: str, scope_hash: str) -> str: ...
