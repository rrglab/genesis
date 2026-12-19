"""VALO Compute & Intelligence Exchange — clearing engine v0 (simulated).

The missing market motor between Resource Matching (discovery) and
TraXin (settlement): DISCOVER -> BID -> CLEAR -> RESERVE -> EXECUTE ->
VERIFY -> SETTLE -> REPRICE, running as bounded clearing rounds.

Consolidated from proposals relayed by njål on 2026-12-19 (Gemini
drafts: blueprint schemas, a FastMCP server, a test client, HEIMEL /
TraXin gate extensions, verify/settle extensions, a hysteresis +
pytest package, a SQLite + power-feed package), fixed and aligned
against the authoritative REHT stack. The proposals were NOT treated
as verified; this module stands on its own tests. Deliberate
deviations from the proposals, each recorded in REPORT.md:

  * HEIMEL gate: offers enter the book only with an attestation issued
    by a SEPARATE issuer (own key, own state) and verified against a
    pinned public key with a persistent nonce registry — the R-MCP
    phase-2 issuer pattern. A shared-secret HMAC minted and verified
    by the same server is self-attestation and is rejected as a design
    (a demo variant, where kept in fixtures, is labelled
    DEMO_NOT_HEIMEL and never used by this engine).
  * Escrow/settlement: no parallel ledger. Reservation and settlement
    go through the actual EconomicInstrumentService
    (valo-economic-instrument/1) behind its HEIMEL-authorised boundary.
  * Migration: the governing hysteresis rule is ABSOLUTE —
        (P_a - P_b) * T_rem > C_checkpoint + C_transfer + C_reload + delta
    with delta = 15-20% of friction. A ratio-only ICY-gain gate is kept
    as an additional recorded guard, never as the rule.
  * Verification MEASURES the artifact in an isolated verifier; a
    caller-supplied score is not an input anywhere. Settlement
    releases ONLY on verified PASS (SUPPORTED_BOUNDED) — there is no
    partial payout for below-threshold scores; below threshold holds /
    disputes, CONTRADICTED refunds. Settlement is claim-once:
    operation_id idempotency in the instrument plus a consumed-proof
    registry here; receipts are append-only, never replaced.
  * Persistence: SQLite, restart-safe. The decision log (scores,
    hysteresis comparisons, price provenance, escrow state at decision
    time) is persisted alongside state, not just snapshots.
  * Price provenance (GAPS G10, added 2026-12-19): an offer's
    price_provenance is part of the attested offer body. Intake accepts
    only PROVIDER_DECLARED — a provider claiming LIVE/FALLBACK asserts
    a fact about REHT's own feed that the exchange cannot verify, and
    is rejected fail-closed; a missing claim degrades to
    PROVIDER_DECLARED, never upward. Clearing decisions record the
    provenance of the offers they actually consumed, per offer — there
    is no caller-supplied blanket price_source and no LIVE default.

Simulated: no real counterparties, no real money. Market windows and
deadlines are second-offsets from engine start; instrument validity
uses wall-clock within wide windows (v0 simplification, see REPORT).
"""
from __future__ import annotations

import base64
import hashlib
import json
import sqlite3
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Mapping

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from .economic_boundary import (
    EconomicReceiptSigner,
    HeimelAuthorizedEconomicInstrument,
    economic_permit_action,
)
from .instrument_service import (
    EconomicInstrumentService,
    InstrumentServiceError,
    InstrumentSpec,
    deposit_payload,
)
from .verification import (
    ExecutionEvidenceReceipt,
    VerificationClaimContract,
    VerificationReceipt,
    VerificationStatus,
    verify_bounded_claim,
)
from .verification_authenticity import TrustedVerifier, receipt_payload

# ------------------------------------------------------------------ constants
PERMIT_SCHEMA = "reht_execution_permit.v1"
PERMIT_DOMAIN = b"VALO-REHT-PERMIT-V1\x00"
CLAIM_CONTRACT_REF = "exchange-verification/1"
DELTA_FRACTION = 0.175            # safety margin on friction (blueprint: 15-20%)
MIN_ICY_GAIN_RATIO = 0.15         # additional guard only, NOT the rule
TRANSFER_EUR_PER_GB = 0.01
POWER_KW = {"H100": 0.70, "A100": 0.40, "L4": 0.30, "RTX4090": 0.45}
DEFAULT_POWER_KW = 0.50
HOLDBACK_BPS = 1000               # 10% risk holdback, per the instrument

# Price provenance (QUALIFICATION.md Part D; GAPS G10). A price's source
# is part of what the price claims (ENTP): the Norwegian feed issues
# LIVE/FALLBACK (power_feed.PriceQuote.source); every other price is
# PROVIDER_DECLARED — the provider names its source in price_source_ref
# and REHT has not read that source independently. A provider-declared
# price is NEVER silently upgraded: the only path from PROVIDER_DECLARED
# to LIVE/FALLBACK is an operator-applied feed quote through
# update_offer_price, which re-stamps the provenance explicitly.
PRICE_PROVENANCE_LIVE = "LIVE"
PRICE_PROVENANCE_FALLBACK = "FALLBACK"
PRICE_PROVENANCE_DECLARED = "PROVIDER_DECLARED"
PRICE_PROVENANCES = frozenset({PRICE_PROVENANCE_LIVE,
                               PRICE_PROVENANCE_FALLBACK,
                               PRICE_PROVENANCE_DECLARED})
# Provenances only REHT's own feed path may issue; a provider submission
# claiming one is an unverifiable self-claim and is rejected at intake.
FEED_PROVENANCES = frozenset({PRICE_PROVENANCE_LIVE,
                              PRICE_PROVENANCE_FALLBACK})


def _canonical(value: Mapping[str, Any]) -> bytes:
    return json.dumps(dict(value), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, default=str).encode("utf-8")


def digest(obj: Any) -> str:
    return hashlib.sha256(_canonical(obj)).hexdigest()


def action_digest(action: Mapping[str, Any]) -> str:
    return "sha256:" + hashlib.sha256(_canonical(action)).hexdigest()


def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode("ascii").rstrip("=")


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


class ExchangeError(ValueError):
    pass


# ==================================================================
# HEIMEL-side issuer — a SEPARATE domain: own key, own SQLite state.
# The exchange holds only the pinned public key. Mirrors the R-MCP
# phase-2 issuer (wc_rmcp_issuer) and its proof format.
# ==================================================================
class IssuerService:
    def __init__(self, db_path: str | Path, *, seed: bytes,
                 issuer_id: str = "heimel-issuer-1", key_id: str = "heimel-key-1"):
        self._priv = Ed25519PrivateKey.from_private_bytes(seed)
        self.issuer_id, self.key_id = issuer_id, key_id
        self._db = Path(db_path)
        with self._connect() as c:
            c.execute("CREATE TABLE IF NOT EXISTS issued("
                      "nonce TEXT PRIMARY KEY, kind TEXT, ref TEXT, at REAL)")

    def _connect(self):
        return sqlite3.connect(self._db)

    def public_key_bytes(self) -> bytes:
        return self._priv.public_key().public_bytes_raw()

    def _issue(self, *, kind: str, permit_ref: str,
               execution_context_hash: str, action: Mapping[str, Any],
               valid_seconds: int = 3600) -> str:
        now = datetime.now(UTC)
        with self._connect() as c:
            n = c.execute("SELECT COUNT(*) FROM issued").fetchone()[0] + 1
            nonce = f"{self.issuer_id}-nonce-{n}"
            c.execute("INSERT INTO issued VALUES (?,?,?,?)",
                      (nonce, kind, permit_ref, now.timestamp()))
            c.commit()
        claims = {
            "schema": PERMIT_SCHEMA, "issuer_id": self.issuer_id,
            "key_id": self.key_id, "permit_ref": permit_ref,
            "execution_context_hash": execution_context_hash,
            "action_digest": action_digest(action), "nonce": nonce,
            "issued_at": now.isoformat(),
            "expires_at": (now + timedelta(seconds=valid_seconds)).isoformat(),
        }
        payload = _canonical(claims)
        sig = self._priv.sign(PERMIT_DOMAIN + payload)
        return f"reht1.{_b64e(payload)}.{_b64e(sig)}"

    def issue_offer_attestation(self, offer: Mapping[str, Any]) -> str:
        """Attest that this exact offer (by digest) may enter the book."""
        od = digest(dict(offer))
        return self._issue(
            kind="offer_attestation", permit_ref=str(offer["offer_id"]),
            execution_context_hash=od,
            action={"action": "offer_attestation", "offer_digest": od,
                    "provider_id": offer["provider_id"]})

    def issue_economic_permit(self, *, permit_ref: str,
                              execution_context_hash: str,
                              action: Mapping[str, Any]) -> str:
        return self._issue(kind="economic_permit", permit_ref=permit_ref,
                           execution_context_hash=execution_context_hash,
                           action=action)


class PermitProofVerifier:
    """Exchange-side verification against the PINNED issuer key.
    Mirrors valo-reht's PermitProofVerifier (vendored in R-MCP phase 2).
    The exchange cannot mint proofs; it can only check them."""

    def __init__(self, *, trusted_keys: Mapping[str, Ed25519PublicKey],
                 trusted_issuers):
        self._keys = dict(trusted_keys)
        self._issuers = frozenset(trusted_issuers)

    def _verify_common(self, proof: str, *, expected_permit_ref: str,
                       expected_context: str,
                       expected_action: Mapping[str, Any],
                       now: datetime) -> dict[str, Any]:
        if not isinstance(proof, str) or not proof.startswith("reht1."):
            raise ExchangeError("proof format unsupported")
        parts = proof.split(".")
        if len(parts) != 3:
            raise ExchangeError("proof malformed")
        payload, sig = _b64d(parts[1]), _b64d(parts[2])
        try:
            claims = json.loads(payload.decode("utf-8"))
        except Exception as e:
            raise ExchangeError("proof claims malformed") from e
        if claims.get("schema") != PERMIT_SCHEMA or payload != _canonical(claims):
            raise ExchangeError("proof schema/canonical form invalid")
        if claims.get("issuer_id") not in self._issuers:
            raise ExchangeError("untrusted issuer")
        key = self._keys.get(str(claims.get("key_id")))
        if key is None:
            raise ExchangeError("untrusted key")
        try:
            key.verify(sig, PERMIT_DOMAIN + payload)
        except InvalidSignature as e:
            raise ExchangeError("proof signature invalid") from e
        if claims.get("permit_ref") != expected_permit_ref:
            raise ExchangeError("proof permit binding mismatch")
        if claims.get("execution_context_hash") != expected_context:
            raise ExchangeError("proof context binding mismatch")
        if claims.get("action_digest") != action_digest(expected_action):
            raise ExchangeError("proof action binding mismatch")
        if not claims.get("nonce"):
            raise ExchangeError("proof nonce required")
        exp = datetime.fromisoformat(claims["expires_at"])
        iss = datetime.fromisoformat(claims["issued_at"])
        if not (iss <= now < exp):
            raise ExchangeError("proof outside validity window")
        return claims

    # economic_boundary.HeimelPermitVerifier protocol:
    def verify(self, proof: str, *, expected_permit_ref: str,
               expected_execution_context_hash: str,
               expected_action: Mapping[str, Any],
               now: datetime) -> dict[str, Any]:
        return self._verify_common(
            proof, expected_permit_ref=expected_permit_ref,
            expected_context=expected_execution_context_hash,
            expected_action=expected_action, now=now)

    def verify_offer_attestation(self, proof: str, *,
                                 offer: Mapping[str, Any],
                                 now: datetime) -> dict[str, Any]:
        od = digest(dict(offer))
        return self._verify_common(
            proof, expected_permit_ref=str(offer["offer_id"]),
            expected_context=od,
            expected_action={"action": "offer_attestation",
                             "offer_digest": od,
                             "provider_id": offer["provider_id"]}, now=now)


# ==================================================================
# Schemas (adopted blueprint, DESIGN.md §3b)
# ==================================================================
@dataclass
class Offer:
    offer_id: str
    provider_id: str
    heimel_attestation: str = ""            # issuer proof, checked at intake
    accelerator: str = "A100"
    count: int = 1
    vram_total_gb: float = 80.0
    asset_class: str = "commercial"
    effective_tflops_fp16: float = 312.0
    energy_source_type: str = "grid"
    energy_price_eur_per_kwh: float = 0.25
    carbon: float = 0.0
    window_start: int = 0                   # seconds offset from engine start
    window_end: int = 10 ** 9
    floor_price_eur_per_hour: float = 1.0
    preemption_notice_sec: int = 0
    min_billing_increment_sec: int = 60
    supports_checkpointing: bool = False
    upload_bandwidth_mbps: float = 100.0
    jurisdiction: str = "NO"
    power_kw_per_unit: float = 0.0          # 0 -> table by accelerator
    # Price provenance, part of the attested offer body (public_dict):
    # changing it after attestation invalidates the issuer proof, exactly
    # like changing the price itself. Default is the weakest claim.
    price_provenance: str = PRICE_PROVENANCE_DECLARED
    price_source_ref: str = ""              # named source for declared prices

    def power_kw(self) -> float:
        return self.power_kw_per_unit or POWER_KW.get(
            self.accelerator, DEFAULT_POWER_KW)

    def hourly_economic_price(self) -> float:
        """P in the hysteresis rule: floor price + energy at spot."""
        return self.floor_price_eur_per_hour + \
            self.power_kw() * self.energy_price_eur_per_kwh

    def public_dict(self) -> dict:
        d = dict(self.__dict__)
        d.pop("heimel_attestation", None)
        return d


@dataclass
class Bid:
    bid_id: str
    buyer_id: str
    traxin_escrow_ref: str = ""
    min_vram_gb: float = 40.0
    estimated_gpu_hours: float = 1.0
    checkpoint_interval_sec: int = 600
    checkpoint_size_gb: float = 8.0
    allowed_jurisdictions: tuple = ("NO",)
    max_price_eur_per_gpu_hour: float = 3.0
    preemption_tolerant: bool = False
    deadline: int = 10 ** 9                 # seconds offset from engine start
    expected_value_eur: float = 0.0         # buyer's valuation of VERIFIED result
    independent_units: bool = False         # batch of independent units (SPLIT-able)
    min_quality_score: float = 0.0
    desired_output: str = "result"

    def effect_digest(self) -> str:
        return digest({"bid_id": self.bid_id, "buyer_id": self.buyer_id,
                       "min_vram_gb": self.min_vram_gb,
                       "gpu_hours": self.estimated_gpu_hours,
                       "desired_output": self.desired_output,
                       "min_quality_score": self.min_quality_score})


@dataclass
class Decision:
    kind: str                               # ASSIGN/SPLIT/MIGRATE/KEEP_HYSTERESIS/
                                            # HOLD/HOLD_INSUFFICIENT_ESCROW/
                                            # SETTLED/DISPUTE_HOLD/REFUNDED/REPRICE
    bid_id: str
    offer_id: str | None
    reason: str
    score: float | None = None
    detail: dict = field(default_factory=dict)


# ==================================================================
# Isolated verifier — MEASURES the artifact; never accepts a score.
# ==================================================================
class StaticVerifierAuthority:
    def __init__(self, trusted: Mapping[str, TrustedVerifier]):
        self._t = dict(trusted)

    def resolve(self, verifier_ref, claim_contract_ref):
        tv = self._t.get(verifier_ref)
        if tv is None or claim_contract_ref not in tv.allowed_claim_contract_refs:
            return None
        return tv


class IsolatedVerifier:
    """Separate domain, own key. Computes the quality score itself from
    the artifact's measured criteria against the quest's registered
    criteria weights. Any 'claimed_score' in the artifact is ignored —
    there is deliberately no parameter for a supplied score."""

    def __init__(self, *, seed: bytes, verifier_ref: str = "exchange-verifier-1"):
        self._priv = Ed25519PrivateKey.from_private_bytes(seed)
        self.verifier_ref = verifier_ref

    def public_key_bytes(self) -> bytes:
        return self._priv.public_key().public_bytes_raw()

    def measure(self, *, criteria_weights: Mapping[str, float],
                artifact: Mapping[str, Any]) -> float:
        measured = artifact.get("criteria") or {}
        total_w = sum(criteria_weights.values())
        if total_w <= 0:
            raise ExchangeError("verifier has no criteria registered")
        got = 0.0
        for name, w in criteria_weights.items():
            if name not in measured:
                raise ExchangeError(f"artifact lacks measured criterion {name}")
            got += w * float(measured[name])
        return got / total_w

    def verify(self, *, job: Mapping[str, Any], artifact: Mapping[str, Any],
               criteria_weights: Mapping[str, float],
               min_quality: float) -> tuple[VerificationReceipt, bytes, float]:
        """Returns (receipt, signature, measured_score)."""
        score = self.measure(criteria_weights=criteria_weights,
                             artifact=artifact)
        authorised = job["effect_digest"]
        artifact_digest = str(artifact.get("artifact_digest", ""))
        now = datetime.now(UTC)
        contract = VerificationClaimContract(
            claim_contract_id=CLAIM_CONTRACT_REF, gcu_id=job["instrument_id"],
            claim_ref="verified-effect",
            source_refs=(f"artifact:{artifact_digest}",),
            pinned_source_digests=(authorised,),
            method_ref="exchange-verifier/measure-v1",
            acceptance_criteria=(f"score>={min_quality}", "digest==authorised"),
            required_evidence=frozenset({"effect_digest", "quality_measurements"}))
        execution = ExecutionEvidenceReceipt(
            receipt_id=f"exec-{job['bid_id']}", gcu_id=job["instrument_id"],
            claim_contract_ref=CLAIM_CONTRACT_REF,
            execution_ref=f"run-{job['bid_id']}",
            carrier_ref=str(job["provider_id"]),
            input_digests=(authorised,), toolchain_refs=("sim-executor/1",),
            evidence_refs=(authorised, f"artifact:{artifact_digest}"),
            started_at=now, completed_at=now)
        contradicted = artifact_digest != authorised
        supported = ()
        if not contradicted and score >= min_quality:
            supported = ("verified-effect",)
        receipt = verify_bounded_claim(
            contract=contract, execution=execution,
            verification_id=f"ver-{job['bid_id']}-{int(now.timestamp()*1000)}",
            verifier_ref=self.verifier_ref, verified_at=now,
            observed_evidence=frozenset({"effect_digest", "quality_measurements"}),
            supported_claim_refs=supported,
            non_claim_refs=("no claim beyond the measured criteria",),
            contradicted=contradicted,
            independence_ref=f"independent-verifier:{self.verifier_ref}")
        return receipt, self._priv.sign(receipt_payload(receipt)), score


# ==================================================================
# The exchange
# ==================================================================
class Exchange:
    def __init__(self, db_path: str | Path, *, service: EconomicInstrumentService,
                 boundary: HeimelAuthorizedEconomicInstrument,
                 proof_verifier: PermitProofVerifier,
                 verifier: IsolatedVerifier):
        self._db_path = Path(db_path)
        self._svc = service
        self._boundary = boundary
        self._pv = proof_verifier
        self._verifier = verifier
        self.t0 = time.time()
        with self._connect() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS offers(offer_id TEXT PRIMARY KEY, body TEXT);
            CREATE TABLE IF NOT EXISTS bids(bid_id TEXT PRIMARY KEY, body TEXT);
            CREATE TABLE IF NOT EXISTS jobs(bid_id TEXT PRIMARY KEY, body TEXT);
            CREATE TABLE IF NOT EXISTS decisions(seq INTEGER PRIMARY KEY AUTOINCREMENT,
                at REAL, kind TEXT, bid_id TEXT, offer_id TEXT, reason TEXT, detail TEXT);
            CREATE TABLE IF NOT EXISTS settlements(operation_id TEXT PRIMARY KEY,
                bid_id TEXT, instrument_id TEXT, state TEXT, detail TEXT, at REAL);
            CREATE TABLE IF NOT EXISTS consumed_proofs(proof_key TEXT PRIMARY KEY,
                bid_id TEXT, at REAL);
            CREATE TABLE IF NOT EXISTS consumed_nonces(nonce TEXT PRIMARY KEY, at REAL);
            CREATE TABLE IF NOT EXISTS price_history(seq INTEGER PRIMARY KEY AUTOINCREMENT,
                offer_id TEXT, price REAL, source TEXT, at REAL);
            """)
            c.commit()

    def _connect(self):
        return sqlite3.connect(self._db_path)

    # ---------------------------------------------------------- persistence
    def _save(self, table: str, key: str, body: Mapping[str, Any]):
        with self._connect() as c:
            c.execute(f"INSERT OR REPLACE INTO {table} VALUES (?,?)",
                      (key, json.dumps(body, sort_keys=True, default=str)))
            c.commit()

    _KEYCOL = {"offers": "offer_id", "bids": "bid_id", "jobs": "bid_id"}

    def _load(self, table: str, key: str) -> dict | None:
        with self._connect() as c:
            row = c.execute(
                f"SELECT body FROM {table} WHERE {self._KEYCOL[table]}=?",
                (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def _all(self, table: str) -> list[dict]:
        with self._connect() as c:
            rows = c.execute(f"SELECT body FROM {table}").fetchall()
        return [json.loads(r[0]) for r in rows]

    def _decide(self, d: Decision, *, price_source: str = "NONE",
                escrow_state: str = "") -> Decision:
        # price_source records the provenance of the prices this decision
        # actually consumed, derived from the offer(s) involved — never a
        # caller-supplied blanket label and never a LIVE default. "NONE"
        # means the decision consumed no price (e.g. HOLD with no
        # feasible offer, REJECTED_OFFER).
        detail = {**d.detail, "price_source": price_source,
                  "escrow_state": escrow_state}
        with self._connect() as c:
            c.execute("INSERT INTO decisions(at,kind,bid_id,offer_id,reason,detail)"
                      " VALUES (?,?,?,?,?,?)",
                      (time.time(), d.kind, d.bid_id, d.offer_id, d.reason,
                       json.dumps(detail, sort_keys=True, default=str)))
            c.commit()
        d.detail = detail
        return d

    def _offer_provenance(self, offer_id: str | None) -> str:
        """Provenance of a stored offer's prices; a body written before
        provenance existed degrades to PROVIDER_DECLARED, never upward."""
        if not offer_id:
            return "NONE"
        body = self._load("offers", offer_id) or {}
        return body.get("price_provenance", PRICE_PROVENANCE_DECLARED)

    def decisions(self) -> list[dict]:
        with self._connect() as c:
            rows = c.execute("SELECT kind,bid_id,offer_id,reason,detail "
                             "FROM decisions ORDER BY seq").fetchall()
        return [{"kind": k, "bid_id": b, "offer_id": o, "reason": r,
                 "detail": json.loads(d)} for k, b, o, r, d in rows]

    # ---------------------------------------------------------- DISCOVER / BID
    def compute_offer(self, offer: Offer) -> dict:
        """Gate: unverified offer NEVER enters the book."""
        # Provenance gate (fail closed, before attestation): the claim
        # must be a known provenance, and a provider submission may only
        # ever claim PROVIDER_DECLARED. LIVE/FALLBACK assert a fact about
        # REHT's own feed (that it answered, or that it failed) which a
        # provider cannot issue and the exchange cannot verify from a
        # submission — accepting one would be a silent upgrade path.
        if offer.price_provenance not in PRICE_PROVENANCES:
            self._decide(Decision(
                "REJECTED_OFFER", offer.offer_id, offer.offer_id,
                f"unknown price_provenance {offer.price_provenance!r}"))
            raise ExchangeError(
                f"unknown price_provenance {offer.price_provenance!r}")
        if offer.price_provenance in FEED_PROVENANCES:
            self._decide(Decision(
                "REJECTED_OFFER", offer.offer_id, offer.offer_id,
                f"price_provenance claim {offer.price_provenance} is "
                f"issuable only by REHT's own feed path, not by a "
                f"provider submission"))
            raise ExchangeError(
                f"price_provenance {offer.price_provenance} cannot be "
                f"claimed at intake; provider submissions are "
                f"PROVIDER_DECLARED")
        now = datetime.now(UTC)
        try:
            claims = self._pv.verify_offer_attestation(
                offer.heimel_attestation, offer=offer.public_dict(), now=now)
        except ExchangeError as e:
            self._decide(Decision("REJECTED_OFFER", offer.offer_id,
                                  offer.offer_id, f"attestation failed: {e}"))
            raise
        nonce = str(claims["nonce"])
        with self._connect() as c:
            try:
                c.execute("INSERT INTO consumed_nonces VALUES (?,?)",
                          (nonce, time.time()))
                c.commit()
            except sqlite3.IntegrityError:
                raise ExchangeError("attestation nonce already consumed (replay)")
        body = offer.public_dict()
        self._save("offers", offer.offer_id, body)
        with self._connect() as c:
            c.execute("INSERT INTO price_history(offer_id,price,source,at)"
                      " VALUES (?,?,?,?)", (offer.offer_id,
                      offer.floor_price_eur_per_hour,
                      offer.price_provenance, time.time()))
            c.commit()
        return {"status": "ACCEPTED_IN_BOOK",
                "order_book_ref": f"book:{offer.offer_id}",
                "expires_at": offer.window_end}

    def compute_bid(self, bid: Bid) -> dict:
        self._save("bids", bid.bid_id, dict(bid.__dict__))
        job = {"bid_id": bid.bid_id, "buyer_id": bid.buyer_id,
               "status": "QUEUED", "offer_id": None, "segments": [],
               "completed_hours": 0.0, "effect_digest": bid.effect_digest(),
               "instrument_id": None, "provider_id": None,
               "locked_cost_eur": None, "criteria_weights": {}}
        self._save("jobs", bid.bid_id, job)
        est = self._best_offer(bid, bid.estimated_gpu_hours)
        return {"status": "QUEUED_FOR_CLEARING",
                "estimated_clear_price_eur":
                    None if est is None else
                    round(est[2]["compute"] / bid.estimated_gpu_hours, 4)}

    def register_criteria(self, bid_id: str, weights: Mapping[str, float]):
        job = self._load("jobs", bid_id)
        job["criteria_weights"] = dict(weights)
        self._save("jobs", bid_id, job)

    # ---------------------------------------------------------- deposits (escrow)
    def deposit(self, *, buyer: str, amount_eur: float, source_ref: str,
                authority_ref: str, authority_key: Ed25519PrivateKey) -> dict:
        amount_minor = int(round(amount_eur * 100))
        sig = authority_key.sign(deposit_payload(
            deposit_id=f"dep-{source_ref}", owner=buyer, unit="EUR",
            amount_minor=amount_minor, source_ref=source_ref))
        return self._svc.register_deposit(
            operation_id=f"op-dep-{source_ref}", deposit_id=f"dep-{source_ref}",
            owner=buyer, unit="EUR", amount_minor=amount_minor,
            source_ref=source_ref, authority_ref=authority_ref, signature=sig)

    def buyer_balance_eur(self, buyer: str) -> float:
        return self._svc.balance(buyer, "EUR") / 100.0

    # ---------------------------------------------------------- scoring
    def _segment_cost(self, offer: Offer, hours: float) -> dict:
        compute = offer.floor_price_eur_per_hour * hours
        energy = offer.power_kw() * offer.energy_price_eur_per_kwh * hours
        return {"compute": compute, "energy": energy,
                "total": compute + energy}

    def _friction(self, bid: Bid, src: Offer, dst: Offer) -> dict:
        """C_checkpoint + C_transfer + C_reload, priced BEFORE deciding."""
        bw_gbps = max(dst.upload_bandwidth_mbps, 1.0) / 8000.0
        transfer_time_h = bid.checkpoint_size_gb / (bw_gbps * 3600.0)
        c_transfer = bid.checkpoint_size_gb * TRANSFER_EUR_PER_GB \
            + transfer_time_h * dst.hourly_economic_price()
        # checkpoint loss = expected work lost since the last checkpoint
        # (half an interval on average), valued at the source price
        lost_h = (bid.checkpoint_interval_sec / 3600.0) / 2.0
        c_checkpoint = lost_h * src.hourly_economic_price()
        c_reload = (dst.min_billing_increment_sec / 3600.0) \
            * dst.hourly_economic_price()
        return {"checkpoint": c_checkpoint, "transfer": c_transfer,
                "reload": c_reload,
                "total": c_checkpoint + c_transfer + c_reload}

    def _feasible(self, bid: Bid, offer: Offer, hours: float,
                  now_off: int) -> str | None:
        if offer.vram_total_gb < bid.min_vram_gb:
            return "vram"
        if offer.jurisdiction not in bid.allowed_jurisdictions:
            return "jurisdiction"
        if offer.floor_price_eur_per_hour > bid.max_price_eur_per_gpu_hour:
            return "above_max_price"
        end = now_off + hours * 3600.0
        if end > bid.deadline:
            return "deadline"
        if end > offer.window_end and not (
                offer.supports_checkpointing and bid.preemption_tolerant):
            return "window"
        return None

    def _score(self, bid: Bid, offer: Offer, hours: float,
               migration: dict | None) -> tuple[float, dict]:
        costs = self._segment_cost(offer, hours)
        mig = migration["total"] if migration else 0.0
        risk = 0.0
        if offer.preemption_notice_sec and \
                offer.preemption_notice_sec < bid.checkpoint_interval_sec:
            risk = 0.02 * bid.expected_value_eur
        denom = costs["total"] + mig + risk
        score = bid.expected_value_eur / denom if denom > 0 else 0.0
        return score, {**costs, "migration": mig, "risk": risk,
                       "denominator": denom}

    def _best_offer(self, bid: Bid, hours: float,
                    now_off: int = 0) -> tuple[Offer, float, dict] | None:
        best = None
        for body in self._all("offers"):
            offer = Offer(**{**body, "heimel_attestation": ""})
            if self._feasible(bid, offer, hours, now_off):
                continue
            score, parts = self._score(bid, offer, hours, None)
            if best is None or score > best[1]:
                best = (offer, score, parts)
        return best

    # ---------------------------------------------------------- CLEAR + RESERVE
    def clear_market(self, *, now_off: int = 0) -> list[Decision]:
        out: list[Decision] = []
        bids = {b["bid_id"]: Bid(**{**b,
                "allowed_jurisdictions": tuple(b["allowed_jurisdictions"])})
                for b in self._all("bids")}
        for bid_id in sorted(bids, key=lambda i: (bids[i].deadline, i)):
            bid = bids[bid_id]
            job = self._load("jobs", bid_id)
            if job["status"] in ("SETTLED", "DISPUTED", "REFUNDED"):
                continue
            remaining = bid.estimated_gpu_hours - job["completed_hours"]
            if remaining <= 0:
                continue
            best = self._best_offer(bid, remaining, now_off)
            cur_id = job.get("offer_id")
            if job["status"] == "ALLOCATED" and cur_id:
                out.append(self._maybe_migrate(bid, job, best, remaining,
                                               now_off))
                continue
            if job["status"] not in ("QUEUED", "HELD_ESCROW"):
                continue
            if best is None:
                # no price was consumed by this decision: provenance NONE
                out.append(self._decide(Decision(
                    "HOLD", bid_id, None,
                    "no feasible offer (vram/jurisdiction/price/window/deadline)")))
                continue
            offer, score, parts = best
            est_cost = parts["compute"]  # escrow locks the compute payment
            if self.buyer_balance_eur(bid.buyer_id) < est_cost - 1e-9:
                job["status"] = "HELD_ESCROW"
                self._save("jobs", bid_id, job)
                out.append(self._decide(Decision(
                    "HOLD_INSUFFICIENT_ESCROW", bid_id, offer.offer_id,
                    f"buyer balance {self.buyer_balance_eur(bid.buyer_id):.2f} "
                    f"< cleared cost {est_cost:.2f}; reserve before work"),
                    price_source=offer.price_provenance,
                    escrow_state="INSUFFICIENT"))
                continue
            job.update({"status": "ALLOCATED", "offer_id": offer.offer_id,
                        "provider_id": offer.provider_id,
                        "locked_cost_eur": parts["compute"],
                        "segments": [{"offer_id": offer.offer_id,
                                      "gpu_hours": remaining,
                                      "price": offer.floor_price_eur_per_hour}]})
            self._save("jobs", bid.bid_id, job)
            assign_detail = {"parts": parts}
            if offer.price_source_ref:
                assign_detail["price_source_ref"] = offer.price_source_ref
            out.append(self._decide(Decision(
                "ASSIGN", bid.bid_id, offer.offer_id,
                f"best ICY score {score:.4f}; cleared cost "
                f"{parts['compute']:.2f} EUR; reserve requires a HEIMEL "
                f"permit proof from the issuer domain", score=score,
                detail=assign_detail),
                price_source=offer.price_provenance,
                escrow_state="ALLOCATED_UNRESERVED"))
        return out

    # ---------------------------------------------------------- RESERVE
    def permit_context(self, bid_id: str) -> tuple[dict, str, int]:
        """The exact action + context a permit proof must bind for the
        job's current allocation, so the composition root can request
        the right proof from the issuer. The exchange never mints it."""
        job = self._load("jobs", bid_id)
        bid_body = self._load("bids", bid_id)
        amount_minor = int(round(job["locked_cost_eur"] * 100))
        total_cap = int(round(bid_body["max_price_eur_per_gpu_hour"]
                              * bid_body["estimated_gpu_hours"] * 100))
        total_cap = max(total_cap, amount_minor)
        now = datetime.now(UTC)
        action = economic_permit_action(
            owner=job["buyer_id"],
            effect_digest=job["effect_digest"], unit="EUR",
            total_cap_minor=total_cap, per_payment_cap_minor=amount_minor,
            valid_from=now.timestamp() - 60,
            valid_until=now.timestamp() + 86400)
        ctx = digest({"bid": bid_id, "offer": job["offer_id"],
                      "amount_minor": amount_minor})
        return action, ctx, amount_minor

    def reserve(self, bid_id: str, *, permit_proof: str,
                action: Mapping[str, Any], execution_context_hash: str,
                amount_minor: int) -> dict:
        """RESERVE: permit (issuer-proved) -> instrument -> fund ->
        start_work. No work exists before a verified deposit funds it.
        The action/context are the exact values the issuer's proof
        binds (they embed timestamps; recomputing them would break the
        binding), supplied by the composition root from permit_context().
        """
        job = self._load("jobs", bid_id)
        if job["status"] != "ALLOCATED":
            raise ExchangeError(f"job {bid_id} not allocated "
                                f"(state {job['status']})")
        ctx = execution_context_hash
        permit_id = f"permit-{bid_id}"
        self._boundary.register_heimel_permit(
            operation_id=f"op-permit-{bid_id}", proof=permit_proof,
            execution_context_hash=ctx, permit_id=permit_id,
            owner=job["buyer_id"], effect_digest=job["effect_digest"],
            unit="EUR", total_cap_minor=action["total_cap_minor"],
            per_payment_cap_minor=amount_minor,
            valid_from=action["valid_from"],
            valid_until=action["valid_until"], now=datetime.now(UTC))
        instrument_id = f"inst-{bid_id}"
        spec = InstrumentSpec(
            instrument_id=instrument_id, need_id=bid_id, purpose="compute",
            buyer=job["buyer_id"],
            contributors={job["provider_id"]: 10000},
            amount_minor=amount_minor, unit="EUR",
            effect_digest=job["effect_digest"], permit_id=permit_id,
            claim_contract_ref=CLAIM_CONTRACT_REF,
            holdback_bps=HOLDBACK_BPS)
        self._svc.create_instrument(
            operation_id=f"op-create-{bid_id}", spec=spec)
        funded = self._svc.fund(operation_id=f"op-fund-{bid_id}",
                                instrument_id=instrument_id,
                                actor=job["buyer_id"])
        self._svc.start_work(operation_id=f"op-start-{bid_id}",
                             instrument_id=instrument_id)
        job.update({"status": "RUNNING", "instrument_id": instrument_id})
        self._save("jobs", bid_id, job)
        self._decide(Decision("RESERVE", bid_id, job["offer_id"],
                              f"escrow funded {amount_minor} minor before work",
                              detail={"funded": funded}),
                     price_source=self._offer_provenance(job["offer_id"]),
                     escrow_state="FUNDED")
        return {"instrument_id": instrument_id, "state": "RUNNING"}

    def record_progress(self, bid_id: str, *, completed_hours: float):
        job = self._load("jobs", bid_id)
        job["completed_hours"] = completed_hours
        self._save("jobs", bid_id, job)

    # ---------------------------------------------------------- migration (priced friction)
    def _maybe_migrate(self, bid: Bid, job: dict, best, remaining: float,
                       now_off: int) -> Decision:
        cur = Offer(**{**self._load("offers", job["offer_id"]),
                       "heimel_attestation": ""})
        if best is None or best[0].offer_id == cur.offer_id:
            return self._decide(Decision(
                "KEEP_HYSTERESIS", bid.bid_id, cur.offer_id,
                "no better feasible offer at re-clear"),
                price_source=cur.price_provenance)
        alt = best[0]
        p_a, p_b = cur.hourly_economic_price(), alt.hourly_economic_price()
        gain = (p_a - p_b) * remaining
        friction = self._friction(bid, cur, alt)
        delta = DELTA_FRACTION * friction["total"]
        threshold = friction["total"] + delta
        # Ratio guard (from the relayed hysteresis proposal): computed
        # on friction-FREE scores and RECORDED, but it does not gate.
        # The absolute rule governs — a ratio can migrate for a trivial
        # absolute gain on a long job or block a clearly profitable
        # move on a short one, so it is a diagnostic, not the rule.
        cur_score, _ = self._score(bid, cur, remaining, None)
        alt_score, _ = self._score(bid, alt, remaining, None)
        ratio_ok = alt_score > cur_score * (1 + MIN_ICY_GAIN_RATIO)
        # A migration comparison consumes TWO prices: the decision
        # records both provenances (current in price_source, candidate
        # in price_source_candidate) — a mixed-provenance comparison is
        # never flattened to a single label.
        cmp_detail = {"gain_eur": round(gain, 4),
                      "friction_eur": round(friction["total"], 4),
                      "friction_parts": {k: round(v, 4)
                                         for k, v in friction.items()},
                      "delta_eur": round(delta, 4),
                      "threshold_eur": round(threshold, 4),
                      "ratio_guard_ok": ratio_ok,
                      "p_a": round(p_a, 4), "p_b": round(p_b, 4),
                      "price_source_candidate": alt.price_provenance,
                      "t_rem_hours": remaining}
        if gain > threshold:
            if bid.independent_units and job["completed_hours"] > 0:
                kind, verb = "SPLIT", \
                    "unstarted units move; in-flight unit finishes in place"
            else:
                kind, verb = "MIGRATE", "checkpoint + transfer + reload priced in"
            done_cost = cur.floor_price_eur_per_hour * job["completed_hours"]
            job["locked_cost_eur"] = round(
                done_cost + alt.floor_price_eur_per_hour * remaining, 4)
            job["offer_id"] = alt.offer_id
            job["provider_id"] = alt.provider_id
            job["segments"].append({"offer_id": alt.offer_id,
                                    "gpu_hours": remaining,
                                    "price": alt.floor_price_eur_per_hour,
                                    "via": kind})
            self._save("jobs", bid.bid_id, job)
            return self._decide(Decision(
                kind, bid.bid_id, alt.offer_id,
                f"gain {gain:.2f} > friction {friction['total']:.2f} + "
                f"delta {delta:.2f}; {verb}", detail=cmp_detail),
                price_source=cur.price_provenance)
        return self._decide(Decision(
            "KEEP_HYSTERESIS", bid.bid_id, cur.offer_id,
            f"gain {gain:.2f} <= friction {friction['total']:.2f} + "
            f"delta {delta:.2f} (absolute rule governs; ratio guard "
            f"ok={ratio_ok} recorded only); repriced without reallocating",
            detail=cmp_detail),
            price_source=cur.price_provenance)

    def update_offer_price(self, offer_id: str, *, floor_price: float | None = None,
                           energy_price: float | None = None,
                           source: str = PRICE_PROVENANCE_DECLARED):
        """Apply a price change AND its provenance, atomically: the
        offer's price_provenance becomes the update's source, so a price
        and the claim about its origin can never drift apart (decision
        derivation in _decide relies on this). The legitimate LIVE /
        FALLBACK path is the operator applying a power_feed quote with
        source=quote.source. An update that names no source degrades
        the provenance to PROVIDER_DECLARED — a price change never
        upgrades a claim by silence."""
        if source not in PRICE_PROVENANCES:
            raise ExchangeError(f"unknown price update source {source!r}")
        body = self._load("offers", offer_id)
        if floor_price is not None:
            body["floor_price_eur_per_hour"] = floor_price
        if energy_price is not None:
            body["energy_price_eur_per_kwh"] = energy_price
        body["price_provenance"] = source
        self._save("offers", offer_id, body)
        with self._connect() as c:
            c.execute("INSERT INTO price_history(offer_id,price,source,at)"
                      " VALUES (?,?,?,?)",
                      (offer_id, body["floor_price_eur_per_hour"], source,
                       time.time()))
            c.commit()

    def run_ticks(self, *, ticks: int, on_tick) -> list[Decision]:
        """Bounded continuous loop: each tick the caller's feed updates
        prices, then the market re-clears. Not an open-ended daemon."""
        out = []
        for i in range(ticks):
            on_tick(self, i)
            out.extend(self.clear_market(now_off=i * 60))
        return out

    # ---------------------------------------------------------- EXECUTE / VERIFY / SETTLE
    def complete_job(self, bid_id: str, *, artifact: Mapping[str, Any],
                     criteria_weights: Mapping[str, float] | None = None
                     ) -> Decision:
        """Execution finished. Verification MEASURES; settlement follows
        the instrument's rule and nothing else."""
        job = self._load("jobs", bid_id)
        if job["status"] != "RUNNING":
            raise ExchangeError(f"job {bid_id} not running (state {job['status']})")
        weights = criteria_weights or job.get("criteria_weights") or {}
        job["completed_hours"] = next(
            b["estimated_gpu_hours"] for b in self._all("bids")
            if b["bid_id"] == bid_id)
        delivered = self._svc.deliver(
            operation_id=f"op-deliver-{bid_id}",
            instrument_id=job["instrument_id"],
            delivered_effect_digest=str(artifact.get("artifact_digest", "")),
            evidence_refs=[f"artifact:{artifact.get('artifact_digest','')}"])
        if delivered["state"] == "DISPUTED":
            job["status"] = "DISPUTED"
            self._save("jobs", bid_id, job)
            receipt, sig, score = self._verifier.verify(
                job=job, artifact=artifact, criteria_weights=weights,
                min_quality=0.0)
            self._svc.refund(operation_id=f"op-refund-{bid_id}",
                             instrument_id=job["instrument_id"],
                             receipt=receipt, signature=sig)
            job["status"] = "REFUNDED"
            self._save("jobs", bid_id, job)
            return self._decide(Decision(
                "REFUNDED", bid_id, job["offer_id"],
                "delivered digest != authorised digest; CONTRADICTED "
                "verification; escrow refunded to buyer",
                detail={"measured_score": score}),
                price_source=self._offer_provenance(job["offer_id"]))
        receipt, sig, score = self._verifier.verify(
            job=job, artifact=artifact, criteria_weights=weights,
            min_quality=self._min_quality(bid_id))
        if receipt.status is not VerificationStatus.SUPPORTED_BOUNDED:
            job["status"] = "DISPUTE_HOLD"
            self._save("jobs", bid_id, job)
            return self._decide(Decision(
                "DISPUTE_HOLD", bid_id, job["offer_id"],
                f"measured score {score:.3f} below threshold; NO release, "
                f"payout 0, escrow held (status {receipt.status.value})",
                detail={"measured_score": score}),
                price_source=self._offer_provenance(job["offer_id"]))
        return self.settle(bid_id, receipt=receipt, signature=sig,
                           measured_score=score)

    def _min_quality(self, bid_id: str) -> float:
        for b in self._all("bids"):
            if b["bid_id"] == bid_id:
                return float(b["min_quality_score"])
        return 0.0

    def settle(self, bid_id: str, *, receipt: VerificationReceipt,
               signature: bytes, measured_score: float | None = None) -> Decision:
        """Claim-once settlement. The verification proof is consumed:
        bound to (bid, artifact digest in receipt evidence, verifier).
        A second settle — same or different proof — is rejected and
        recorded, never silently replaced."""
        job = self._load("jobs", bid_id)
        proof_key = digest({"bid": bid_id,
                            "verification_id": receipt.verification_id,
                            "evidence": list(receipt.evidence_refs),
                            "verifier": receipt.verifier_ref})
        with self._connect() as c:
            row = c.execute("SELECT operation_id FROM settlements "
                            "WHERE bid_id=?", (bid_id,)).fetchone()
            if row or c.execute("SELECT 1 FROM consumed_proofs WHERE "
                                "proof_key=?", (proof_key,)).fetchone():
                c.execute("INSERT INTO decisions(at,kind,bid_id,offer_id,"
                          "reason,detail) VALUES (?,?,?,?,?,?)",
                          (time.time(), "SETTLE_REJECTED_REPLAY", bid_id,
                           job.get("offer_id"),
                           "settlement already consumed for this bid/proof; "
                           "claim-once, append-only",
                           json.dumps({"proof_key": proof_key})))
                c.commit()
                raise ExchangeError("settlement already consumed (claim-once)")
        op_id = f"op-settle-{bid_id}"
        result = self._svc.settle_verified(
            operation_id=op_id, instrument_id=job["instrument_id"],
            receipt=receipt, signature=signature)
        with self._connect() as c:
            c.execute("INSERT INTO settlements VALUES (?,?,?,?,?,?)",
                      (op_id, bid_id, job["instrument_id"], result["state"],
                       json.dumps(result, sort_keys=True, default=str),
                       time.time()))
            c.execute("INSERT INTO consumed_proofs VALUES (?,?,?)",
                      (proof_key, bid_id, time.time()))
            c.commit()
        job["status"] = "SETTLED"
        self._save("jobs", bid_id, job)
        self._reprice_after_settlement(job)
        return self._decide(Decision(
            "SETTLED", bid_id, job["offer_id"],
            f"verified PASS (measured score {measured_score}); released "
            f"{result['distribution']} minus holdback "
            f"{result['holdback_minor']} minor held for second verification",
            detail={"distribution": result["distribution"],
                    "holdback_minor": result["holdback_minor"],
                    "measured_score": measured_score}),
            price_source=self._offer_provenance(job["offer_id"]))

    def settle_on_self_report(self, bid_id: str, *, claimed_score: float):
        """There is deliberately no such path. An executor's own report
        of completion/score can never trigger settlement."""
        raise ExchangeError(
            "self-reported completion/score cannot settle; settlement "
            "requires an independent measured verification PASS")

    def release_holdback(self, bid_id: str, *, artifact: Mapping[str, Any],
                         criteria_weights: Mapping[str, float]) -> dict:
        job = self._load("jobs", bid_id)
        receipt, sig, _ = self._verifier.verify(
            job=job, artifact=artifact, criteria_weights=criteria_weights,
            min_quality=self._min_quality(bid_id))
        if receipt.status is not VerificationStatus.SUPPORTED_BOUNDED:
            raise ExchangeError("holdback release requires a second "
                                "independent PASS")
        return self._svc.release_holdback(
            operation_id=f"op-holdback-{bid_id}",
            instrument_id=job["instrument_id"], receipt=receipt, signature=sig)

    def _reprice_after_settlement(self, job: dict):
        body = self._load("offers", job["offer_id"])
        settled = sum(1 for j in self._all("jobs") if j["status"] == "SETTLED")
        factor = 1.05 if settled >= 2 else 0.95
        new_price = max(0.01, body["floor_price_eur_per_hour"] * factor)
        body["floor_price_eur_per_hour"] = new_price
        self._save("offers", job["offer_id"], body)
        with self._connect() as c:
            c.execute("INSERT INTO price_history(offer_id,price,source,at)"
                      " VALUES (?,?,?,?)", (job["offer_id"], new_price,
                                            "REPRICE_ON_VERIFIED_SETTLEMENT",
                                            time.time()))
            c.commit()
        # The repriced price is exchange-generated FROM the offer's
        # existing price basis; no feed event occurred, so the offer's
        # price_provenance is unchanged — a settlement reprice is not a
        # provenance upgrade.
        self._decide(Decision("REPRICE", job["bid_id"], job["offer_id"],
                              f"floor repriced to {new_price:.4f} on verified "
                              f"settlement count {settled}"),
                     price_source=body.get("price_provenance",
                                           PRICE_PROVENANCE_DECLARED))

    # ---------------------------------------------------------- order book
    def get_order_book(self) -> dict:
        return {"offers": self._all("offers"), "bids": self._all("bids"),
                "jobs": self._all("jobs"),
                "decisions": self.decisions()}

    def checkpoint(self, *, bid_id: str, offer_id: str) -> dict:
        """compute.checkpoint surface: priced, hashed, recorded."""
        bid_body = self._load("bids", bid_id)
        h = digest({"bid": bid_id, "offer": offer_id,
                    "size_gb": bid_body["checkpoint_size_gb"]})
        return {"checkpoint_hash": h,
                "bytes_written": int(bid_body["checkpoint_size_gb"] * 1e9),
                "resume_overhead_sec": bid_body["checkpoint_interval_sec"] // 10}


# ==================================================================
# ICY strategy fixtures (adopted from the relayed simulator proposal,
# re-derived here): three strategies x three scenarios. Scenario 3's
# min-quality is a HARD GATE, not a ranking preference.
# ==================================================================
ICY_STRATEGIES = {
    "new_h100_cloud": {"price_eur_per_hour": 1.80, "power_kw": 0.70,
                       "quality_cap": 0.97, "hours_multiplier": 1.0,
                       "asset_class": "new_cloud"},
    "sunk_a100": {"price_eur_per_hour": 2.40, "power_kw": 0.40,
                  "quality_cap": 0.90, "hours_multiplier": 1.6,
                  "asset_class": "depreciated_sunk",
                  "sunk_margin_eur_per_hour": 0.05},
    "local_small_cbs": {"price_eur_per_hour": 0.30, "power_kw": 0.30,
                        "quality_cap": 0.85, "hours_multiplier": 10.0,
                        "asset_class": "local"},
}


CURTAILMENT_THRESHOLD_EUR_KWH = 0.05


def icy_for_strategy(name: str, *, power_price_eur_per_kwh: float,
                     value_eur: float, base_hours: float,
                     min_quality: float) -> dict:
    """Verified value per total buyer-side cost, hard quality gate.

    Price semantics per strategy: a commercial cloud charges its list
    price; a sunk asset charges the market price in normal times, but
    when power is curtailed (spot at/below the threshold) its price
    collapses to margin + energy, because its capital is already
    written down — that asymmetry is the Intelligence Refinery thesis,
    expressed as a fixture, not smuggled in as a constant."""
    s = ICY_STRATEGIES[name]
    if s["quality_cap"] < min_quality:
        return {"strategy": name, "gated_out": True, "icy": 0.0,
                "cost_eur": None,
                "reason": f"quality cap {s['quality_cap']} < min {min_quality} "
                          f"(hard gate)"}
    if s["asset_class"] == "depreciated_sunk" and \
            power_price_eur_per_kwh <= CURTAILMENT_THRESHOLD_EUR_KWH:
        price = s["sunk_margin_eur_per_hour"] + \
            s["power_kw"] * max(power_price_eur_per_kwh, 0.0)
    else:
        price = s["price_eur_per_hour"]
    hours = base_hours * s["hours_multiplier"]
    cost = price * hours
    return {"strategy": name, "gated_out": False,
            "icy": value_eur / cost if cost > 0 else 0.0,
            "cost_eur": round(cost, 4), "reason": "scored"}
