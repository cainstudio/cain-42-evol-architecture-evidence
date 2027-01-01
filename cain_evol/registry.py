"""SQLite event log with transactional replay protection and external head pinning."""
from dataclasses import asdict
import json
import sqlite3

from .contracts import Proposal, digest, fingerprint, hexhash, identifier, require
from .evaluation import FAILURES, metrics_ok, verify_result
from .governance import check_permit

GENESIS = "0" * 64


def event_hash(seq, previous, event):
    return digest({"seq": seq, "previous": previous, "event": event})


def replay(entries, expected_head=None):
    candidates, sources, nonces = {}, set(), set()
    head = GENESIS
    for index, (seq, previous, record, chain) in enumerate(entries, 1):
        require(seq == index and previous == head and chain == event_hash(seq, previous, record),
                "corrupt registry chain")
        head = chain
        kind, identity = record["kind"], record["candidate"]
        require(identifier(identity), "invalid candidate identity")
        if kind in ("ROOT", "PROPOSAL"):
            sha = record["source_hash"]
            require(identity not in candidates and hexhash(sha) and sha not in sources,
                    "duplicate candidate or source")
            if kind == "ROOT":
                require(not candidates and record["parent"] is None, "invalid root")
            else:
                p = Proposal.parse(record["proposal"])
                require(p.candidate == identity and p.parent == record["parent"]
                        and p.parent in candidates and p.source_hash == sha, "broken proposal lineage")
            sources.add(sha)
            candidates[identity] = record.copy() | {"status": "UNEVALUATED", "evaluations": [],
                                                     "reproducibility": "NOT_REPRODUCED"}
        elif kind == "EVALUATION":
            require(identity in candidates and candidates[identity]["kind"] == "PROPOSAL",
                    "missing evaluated proposal")
            c, r = candidates[identity], record["receipt"]
            permit = record["permit"]
            require(identifier(r["nonce"]) and r["nonce"] not in nonces and r["candidate"] == identity
                    and r["source_hash"] == c["source_hash"] and r["proposal_hash"] == c["proposal"]["proposal_hash"]
                    and r["family"] == c["proposal"]["family"] and hexhash(r["benchmark_hash"])
                    and hexhash(r["evaluator_hash"]) and r["failure"] in ("", *FAILURES)
                    and (r["scores"] == [] if r["failure"] == "NO_FIXTURE" else metrics_ok(tuple(r["scores"])))
                    and all(x["receipt"]["evaluator_hash"] != r["evaluator_hash"] for x in c["evaluations"])
                    and r["mode"] == "SYNTHETIC_ONLY" and digest(r) == record["receipt_hash"]
                    and hexhash(record["signature"]) and hexhash(record["permit_signature"])
                    and all(permit[k] == r[k] for k in ("nonce", "candidate", "proposal_hash", "source_hash",
                                                       "evaluator_hash", "family")),
                    "corrupt receipt or replay")
            nonces.add(r["nonce"])
            c["evaluations"].append(record)
            failures = [x["receipt"]["failure"] for x in c["evaluations"] if x["receipt"]["failure"]]
            c["status"] = "MOCK_REJECTED" if failures else "MOCK_ELIGIBLE"
            c["rejections"] = failures
            c["reproducibility"] = "SYNTHETIC_FIXTURE_ONLY"
        else:
            raise ValueError("unknown event")
    require(expected_head is None or expected_head == head, "registry checkpoint mismatch")
    return candidates, nonces, head


class Registry:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS log (
            seq INTEGER PRIMARY KEY, previous TEXT NOT NULL, record TEXT NOT NULL, chain TEXT NOT NULL UNIQUE)""")

    def close(self):
        self.db.close()

    def entries(self):
        entries = [(seq, prior, json.loads(record), chain)
                   for seq, prior, record, chain in self.db.execute("SELECT * FROM log ORDER BY seq")]
        require(all(seq == i for i, (seq, *_rest) in enumerate(entries, 1)), "registry sequence has gaps")
        return entries

    def verify(self, expected_head=None):
        return replay(self.entries(), expected_head)

    def _append(self, make):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            entries = self.entries()
            candidates, nonces, head = replay(entries)
            record = make(candidates, nonces)
            seq = len(entries) + 1
            chain = event_hash(seq, head, record)
            # Check canonical persisted representation before committing.
            packed = json.dumps(record, sort_keys=True, allow_nan=False)
            replay([*entries, (seq, head, json.loads(packed), chain)])
            self.db.execute("INSERT INTO log VALUES (?, ?, ?, ?)", (seq, head, packed, chain))
            self.db.commit()
            return chain
        except BaseException:
            self.db.rollback()
            raise

    def seed(self, identity, opaque_bytes):
        require(type(opaque_bytes) is bytes, "expected opaque baseline bytes")
        return self._append(lambda *_: {"kind": "ROOT", "candidate": identity,
                                       "parent": None, "source_hash": fingerprint(opaque_bytes)})

    def submit(self, payload, opaque_bytes):
        p = Proposal.parse(payload)
        require(type(opaque_bytes) is bytes and fingerprint(opaque_bytes) == p.source_hash,
                "candidate source mismatch")
        return self._append(lambda *_: {"kind": "PROPOSAL", "candidate": p.candidate, "parent": p.parent,
                                       "source_hash": p.source_hash, "proposal": p.payload()})

    def record_mock(self, *, permit, permit_mac, authorizer_key, receipt, receipt_mac,
                    evaluator_key, evaluator, now, roles, opaque_bytes):
        require(type(opaque_bytes) is bytes and hmac_keys_distinct(authorizer_key, evaluator_key),
                "invalid synthetic trust separation or source")

        def make(candidates, nonces):
            require(permit.nonce not in nonces, "replayed authorization")
            c = candidates.get(permit.candidate)
            require(c is not None and c["kind"] == "PROPOSAL", "unknown candidate")
            p = Proposal.parse(c["proposal"])
            check_permit(permit, permit_mac, authorizer_key, p, evaluator.config, now,
                         fingerprint(opaque_bytes), roles)
            verify_result(receipt, receipt_mac, evaluator_key, evaluator, permit)
            return {"kind": "EVALUATION", "candidate": p.candidate, "receipt": asdict(receipt),
                    "receipt_hash": receipt.identity, "signature": receipt_mac,
                    "permit": asdict(permit), "permit_signature": permit_mac, "admitted_at": now}

        return self._append(make)


def hmac_keys_distinct(authorizer_key, evaluator_key):
    return type(authorizer_key) is bytes and type(evaluator_key) is bytes and authorizer_key != evaluator_key
