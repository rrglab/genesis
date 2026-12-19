"""PROVIDER_DECLARED price provenance (QUALIFICATION.md Part D; GAPS G10).

Expected outcomes are derived from the locked rules: price provenance
propagates from the offer into every decision taken on it; a
provider-declared price is never silently upgraded to LIVE; provenance
claims the exchange cannot verify fail closed. Simulation proves
mechanism behaviour, not a market.
"""
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from traxin.economic_boundary import (  # noqa: E402
    EconomicReceiptSigner,
    HeimelAuthorizedEconomicInstrument,
)
from traxin.compute_exchange import (  # noqa: E402
    CLAIM_CONTRACT_REF,
    PRICE_PROVENANCE_DECLARED,
    PRICE_PROVENANCE_FALLBACK,
    PRICE_PROVENANCE_LIVE,
    Bid,
    Exchange,
    ExchangeError,
    IsolatedVerifier,
    IssuerService,
    Offer,
    PermitProofVerifier,
    StaticVerifierAuthority,
)
from traxin.instrument_service import EconomicInstrumentService  # noqa: E402
from traxin.verification_authenticity import TrustedVerifier  # noqa: E402

SEED_ISSUER = bytes([11] * 32)
SEED_BANK = bytes([22] * 32)
SEED_VERIFIER = bytes([33] * 32)
SEED_SIGNER = bytes([44] * 32)
WIDE = (datetime(2026, 1, 1, tzinfo=UTC), datetime(2036, 1, 1, tzinfo=UTC))


def make_world(tmp_path) -> SimpleNamespace:
    issuer = IssuerService(tmp_path / "issuer.db", seed=SEED_ISSUER)
    pv = PermitProofVerifier(
        trusted_keys={"heimel-key-1": Ed25519PublicKey.from_public_bytes(
            issuer.public_key_bytes())},
        trusted_issuers={"heimel-issuer-1"})
    verifier = IsolatedVerifier(seed=SEED_VERIFIER)
    authority = StaticVerifierAuthority({
        "exchange-verifier-1": TrustedVerifier(
            verifier_ref="exchange-verifier-1",
            public_key=verifier.public_key_bytes(),
            allowed_claim_contract_refs=frozenset({CLAIM_CONTRACT_REF}),
            valid_from=WIDE[0], valid_until=WIDE[1])})
    bank_priv = Ed25519PrivateKey.from_private_bytes(SEED_BANK)
    service = EconomicInstrumentService(
        tmp_path / "instrument.db",
        deposit_authorities={
            "bank-1": bank_priv.public_key().public_bytes_raw()},
        verifier_authority=authority)
    signer = EconomicReceiptSigner(
        issuer_id="traxin-settlement", key_id="settle-key-1",
        private_key=Ed25519PrivateKey.from_private_bytes(SEED_SIGNER))
    boundary = HeimelAuthorizedEconomicInstrument(
        service, permit_verifier=pv, receipt_signer=signer)
    ex = Exchange(tmp_path / "exchange.db", service=service,
                  boundary=boundary, proof_verifier=pv, verifier=verifier)
    return SimpleNamespace(issuer=issuer, pv=pv, verifier=verifier,
                           service=service, boundary=boundary, ex=ex,
                           bank_priv=bank_priv, tmp=tmp_path)


def offer(w: SimpleNamespace, **kw) -> Offer:
    base = dict(offer_id="off-x", provider_id="prov-x")
    base.update(kw)
    o = Offer(**base)
    o.heimel_attestation = w.issuer.issue_offer_attestation(o.public_dict())
    return o


def fund(w, buyer="buyer-1", eur=1000.0, ref="src-1"):
    return w.ex.deposit(buyer=buyer, amount_eur=eur, source_ref=ref,
                        authority_ref="bank-1", authority_key=w.bank_priv)


# ------------------------------------------------- D1: provenance is attested
def test_default_provenance_is_declared_never_live(tmp_path):
    o = Offer(offer_id="o1", provider_id="p1")
    assert o.price_provenance == PRICE_PROVENANCE_DECLARED
    assert o.public_dict()["price_provenance"] == PRICE_PROVENANCE_DECLARED


def test_provenance_tamper_after_attestation_invalidates_proof(tmp_path):
    w = make_world(tmp_path)
    o = offer(w, offer_id="off-tamper")
    # the provider upgrades its own claim after the issuer attested the body
    o.price_provenance = PRICE_PROVENANCE_LIVE
    with pytest.raises(ExchangeError):
        w.ex.compute_offer(o)
    assert w.ex.get_order_book()["offers"] == []


def test_declared_offer_round_trips_with_source_ref(tmp_path):
    w = make_world(tmp_path)
    o = offer(w, offer_id="off-de", jurisdiction="DE",
              price_provenance=PRICE_PROVENANCE_DECLARED,
              price_source_ref="provider price list 2026-12, v3")
    res = w.ex.compute_offer(o)
    assert res["status"] == "ACCEPTED_IN_BOOK"
    body = w.ex.get_order_book()["offers"][0]
    assert body["price_provenance"] == PRICE_PROVENANCE_DECLARED
    assert body["price_source_ref"] == "provider price list 2026-12, v3"


# ------------------------------------- D2: intake rejects feed-provenance claims
def test_intake_rejects_self_claimed_live(tmp_path):
    w = make_world(tmp_path)
    o = offer(w, offer_id="off-live", price_provenance=PRICE_PROVENANCE_LIVE)
    with pytest.raises(ExchangeError):
        w.ex.compute_offer(o)
    assert w.ex.get_order_book()["offers"] == []
    rejected = [d for d in w.ex.decisions()
                if d["kind"] == "REJECTED_OFFER"]
    assert rejected and "LIVE" in rejected[-1]["reason"]


def test_intake_rejects_self_claimed_fallback(tmp_path):
    w = make_world(tmp_path)
    o = offer(w, offer_id="off-fb",
              price_provenance=PRICE_PROVENANCE_FALLBACK)
    with pytest.raises(ExchangeError):
        w.ex.compute_offer(o)
    assert w.ex.get_order_book()["offers"] == []


def test_intake_rejects_unknown_provenance(tmp_path):
    w = make_world(tmp_path)
    o = offer(w, offer_id="off-unk", price_provenance="TRUST_ME")
    with pytest.raises(ExchangeError):
        w.ex.compute_offer(o)
    assert w.ex.get_order_book()["offers"] == []


# ------------------------------- D3: decisions carry the consumed offers' provenance
def test_assign_records_declared_provenance_and_source_ref(tmp_path):
    w = make_world(tmp_path)
    fund(w)
    w.ex.compute_offer(offer(
        w, offer_id="off-de", jurisdiction="DE",
        price_provenance=PRICE_PROVENANCE_DECLARED,
        price_source_ref="EPEX day-ahead DE, provider copy"))
    w.ex.compute_bid(Bid(bid_id="bid-1", buyer_id="buyer-1",
                         allowed_jurisdictions=("DE",),
                         expected_value_eur=500.0))
    w.ex.clear_market()
    assigns = [d for d in w.ex.decisions() if d["kind"] == "ASSIGN"]
    assert assigns
    d = assigns[0]["detail"]
    assert d["price_source"] == PRICE_PROVENANCE_DECLARED
    assert d["price_source_ref"] == "EPEX day-ahead DE, provider copy"


def test_no_decision_is_stamped_live_by_default(tmp_path):
    w = make_world(tmp_path)
    fund(w)
    w.ex.compute_offer(offer(w, offer_id="off-no"))
    w.ex.compute_bid(Bid(bid_id="bid-1", buyer_id="buyer-1",
                         expected_value_eur=500.0))
    w.ex.clear_market()
    for d in w.ex.decisions():
        assert d["detail"].get("price_source") != PRICE_PROVENANCE_LIVE, d


def test_migration_comparison_records_both_provenances(tmp_path):
    w = make_world(tmp_path)
    fund(w, eur=5000.0)
    # current allocation: a declared-price node in DE
    w.ex.compute_offer(offer(
        w, offer_id="off-cur", jurisdiction="DE", accelerator="A100",
        floor_price_eur_per_hour=2.40, energy_price_eur_per_kwh=0.0,
        price_provenance=PRICE_PROVENANCE_DECLARED,
        price_source_ref="provider list"))
    w.ex.compute_bid(Bid(bid_id="bid-1", buyer_id="buyer-1",
                         allowed_jurisdictions=("DE", "NO"),
                         estimated_gpu_hours=60.0,
                         checkpoint_interval_sec=600, checkpoint_size_gb=8.0,
                         max_price_eur_per_gpu_hour=3.0,
                         expected_value_eur=5000.0))
    w.ex.clear_market()
    # a Norwegian feed-priced node appears; the operator applies a LIVE
    # feed quote to it (the only legitimate LIVE path), then re-clears
    w.ex.compute_offer(offer(w, offer_id="off-feed", jurisdiction="NO",
                             accelerator="A100",
                             floor_price_eur_per_hour=2.40,
                             energy_price_eur_per_kwh=0.0))
    w.ex.update_offer_price("off-feed", floor_price=0.05,
                            source=PRICE_PROVENANCE_LIVE)
    ds = w.ex.clear_market()
    mig = [d for d in w.ex.decisions() if d["kind"] in
           ("MIGRATE", "SPLIT", "KEEP_HYSTERESIS")]
    assert mig
    d = mig[-1]["detail"]
    assert d["price_source"] == PRICE_PROVENANCE_DECLARED       # current
    assert d["price_source_candidate"] == PRICE_PROVENANCE_LIVE  # candidate


# ------------------------------- D4: updates and repricing never silently upgrade
def test_feed_update_restamps_provenance_explicitly(tmp_path):
    w = make_world(tmp_path)
    w.ex.compute_offer(offer(w, offer_id="off-no"))
    body = w.ex.get_order_book()["offers"][0]
    assert body["price_provenance"] == PRICE_PROVENANCE_DECLARED
    w.ex.update_offer_price("off-no", floor_price=0.42,
                            source=PRICE_PROVENANCE_FALLBACK)
    body = w.ex.get_order_book()["offers"][0]
    assert body["price_provenance"] == PRICE_PROVENANCE_FALLBACK
    assert body["floor_price_eur_per_hour"] == 0.42


def test_update_rejects_unknown_source(tmp_path):
    w = make_world(tmp_path)
    w.ex.compute_offer(offer(w, offer_id="off-no"))
    with pytest.raises(ExchangeError):
        w.ex.update_offer_price("off-no", floor_price=0.42, source="MAGIC")
    body = w.ex.get_order_book()["offers"][0]
    assert body["price_provenance"] == PRICE_PROVENANCE_DECLARED


def test_declared_price_history_rows_carry_provenance(tmp_path):
    w = make_world(tmp_path)
    w.ex.compute_offer(offer(w, offer_id="off-de", jurisdiction="DE",
                             price_provenance=PRICE_PROVENANCE_DECLARED,
                             price_source_ref="provider list"))
    import sqlite3
    rows = w.ex._connect().execute(
        "SELECT source FROM price_history WHERE offer_id='off-de'"
    ).fetchall()
    assert rows and rows[0][0] == PRICE_PROVENANCE_DECLARED
