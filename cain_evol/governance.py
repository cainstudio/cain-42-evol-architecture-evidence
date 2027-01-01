"""Synthetic trust fixtures. These records cannot grant real execution."""
from dataclasses import asdict, dataclass
import hmac

from .contracts import digest, hexhash, identifier, instant, require, units


def sign(data, fixture_key):
    require(type(fixture_key) is bytes and len(fixture_key) >= 16, "invalid test signer key")
    return hmac.digest(fixture_key, digest(data).encode(), "sha256").hex()


def authenticate(data, mac, fixture_key):
    require(hexhash(mac) and hmac.compare_digest(sign(data, fixture_key), mac), "invalid mock signature")


@dataclass(frozen=True, slots=True)
class Permit:
    nonce: str
    proposer: str
    authorizer: str
    executor: str
    verifier: str
    candidate: str
    proposal_hash: str
    source_hash: str
    evaluator_hash: str
    family: str
    budget: int
    issued: str
    expires: str
    environment: str = "SYNTHETIC_ONLY"

    def check(self, proposal, config, now, actual_source_hash, roles):
        ids = (self.proposer, self.authorizer, self.executor, self.verifier)
        require(all(identifier(x) for x in (*ids, self.nonce)) and len(set(ids)) == 4
                and tuple(roles) == ids and config.evaluator not in ids,
                "configured roles must be distinct and match the permit")
        require(self.environment == "SYNTHETIC_ONLY", "real execution is disabled")
        require(instant(self.issued) <= instant(now) < instant(self.expires)
                and instant(proposal.timestamp) <= instant(self.issued), "expired or invalid timeline")
        require((self.candidate, self.proposal_hash, self.source_hash, self.family) ==
                (proposal.candidate, proposal.proposal_hash, proposal.source_hash, proposal.family),
                "wrong proposal scope")
        require(actual_source_hash == self.source_hash, "candidate source mismatch")
        require(self.evaluator_hash == config.identity and self.family in config.families
                and units(self.budget) and proposal.estimated_units <= self.budget <= config.budget,
                "wrong evaluator scope or budget")


def check_permit(permit, signature, key, proposal, config, now, actual_source_hash, roles):
    authenticate(asdict(permit), signature, key)
    permit.check(proposal, config, now, actual_source_hash, roles)


def candidate_execution_allowed():
    """No dispatch, host-attestation override, or production permit path."""
    return False


INTEGRATIONS = ("MCPGate", "PROOFLOOP", "FALSEWORK", "Governed Memory",
                "Quorum Audit", "Flight Recorder", "ClawX")
