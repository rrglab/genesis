"""VALO Compute & Intelligence Exchange v0 — mechanism tests.

Every expected outcome here was RE-DERIVED from the governing rules
(absolute hysteresis, instrument settlement rule, measured-not-supplied
verification, claim-once), not copied from the relayed proposals'
claimed outputs. Simulation proves mechanism behaviour, not a market.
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
    Bid,
    Exchange,
    ExchangeError,
    IsolatedVerifier,
    IssuerService,
    Offer,
    PermitProofVerifier,
    StaticVerifierAuthority,
    icy_for_strategy,
)
from traxin.instrument_service import EconomicInstrumentService  # noqa: E402
from traxin.power_feed import (  # noqa: E402
    fetch_spot_price,
    node_price_eur_per_hour,
)
from traxin.verification_authenticity import TrustedVerifier  # noqa: E402

SEED_ISSUER = bytes([11] * 32)
SEED_BANK = bytes([22] * 32)
SEED_VERIFIER = bytes([33] * 32)
SEED_SIGNER = bytes([44] * 32)
SEED_ROGUE = bytes([99] * 32)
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


def reserve(w, bid_id):
    action, ctx, amount = w.ex.permit_context(bid_id)
    proof = w.issuer.issue_economic_permit(
        permit_ref=f"permit-{bid_id}", execution_context_hash=ctx,
        action=action)
    return w.ex.reserve(bid_id, permit_proof=proof, action=action,
                        execution_context_hash=ctx, amount_minor=amount)


def kinds(w, bid_id=None):
    return [d["kind"] for d in w.ex.decisions()
            if bid_id is None or d["bid_id"] == bid_id]


# ------------------------------------------------------------------ gates
def test_rogue_offer_rejected(tmp_path):
    w = make_world(tmp_path)
    rogue = Offer(offer_id="off-rogue", provider_id="prov-rogue",
                  heimel_attestation="reht1.forged.nope")
    with pytest.raises(ExchangeError):
        w.ex.compute_offer(rogue)
    assert w.ex.get_order_book()["offers"] == []
    # an attestation from an UNPINNED key is equally rejected
    other = IssuerService(tmp_path / "other.db", seed=SEED_ROGUE,
                          issuer_id="heimel-issuer-1", key_id="heimel-key-1")
    o2 = Offer(offer_id="off-rogue2", provider_id="prov-rogue")
    o2.heimel_attestation = other.issue_offer_attestation(o2.public_dict())
    with pytest.raises(ExchangeError):
        w.ex.compute_offer(o2)
    assert w.ex.get_order_book()["offers"] == []


def test_offer_attestation_replay_rejected(tmp_path):
    w = make_world(tmp_path)
    o = offer(w, offer_id="off-1")
    w.ex.compute_offer(o)
    with pytest.raises(ExchangeError):
        w.ex.compute_offer(o)  # same proof: nonce already consumed


def test_escrow_hold_then_topup_then_clear(tmp_path):
    w = make_world(tmp_path)
    w.ex.compute_offer(offer(w, offer_id="off-cloud", provider_id="prov-cloud",
                             accelerator="H100", floor_price_eur_per_hour=1.80))
    fund(w, eur=50.0, ref="src-a")
    bid = Bid(bid_id="bid-1", buyer_id="buyer-1", estimated_gpu_hours=60,
              max_price_eur_per_gpu_hour=3.00, expected_value_eur=500.0)
    w.ex.compute_bid(bid)
    w.ex.clear_market()
    assert "HOLD_INSUFFICIENT_ESCROW" in kinds(w, "bid-1")
    assert w.ex.buyer_balance_eur("buyer-1") == 50.0  # nothing debited
    fund(w, eur=200.0, ref="src-b")  # top-up ADDS (real deposit semantics)
    assert w.ex.buyer_balance_eur("buyer-1") == 250.0
    w.ex.clear_market()
    assert "ASSIGN" in kinds(w, "bid-1")


# ------------------------------------------------------------------ lifecycle
def lifecycle_world(tmp_path, *, floor=1.80, hours=10.0, value=500.0,
                    max_price=3.00, min_quality=0.92):
    w = make_world(tmp_path)
    w.ex.compute_offer(offer(
        w, offer_id="off-cloud", provider_id="prov-cloud",
        accelerator="H100", floor_price_eur_per_hour=floor))
    fund(w, eur=1000.0, ref="src-life")
    bid = Bid(bid_id="bid-life", buyer_id="buyer-1",
              estimated_gpu_hours=hours, max_price_eur_per_gpu_hour=max_price,
              expected_value_eur=value, min_quality_score=min_quality,
              checkpoint_interval_sec=600, checkpoint_size_gb=8.0)
    w.ex.compute_bid(bid)
    w.ex.clear_market()
    reserve(w, "bid-life")
    return w, bid


def good_artifact(bid, score_parts=None):
    return {"artifact_digest": bid.effect_digest(),
            "criteria": score_parts or {"correctness": 0.94, "coverage": 0.94},
            "claimed_score": 0.99}  # present but must be IGNORED


def test_full_lifecycle_settle_holdback_refund_of_excess(tmp_path):
    w, bid = lifecycle_world(tmp_path)
    weights = {"correctness": 0.5, "coverage": 0.5}
    d = w.ex.complete_job("bid-life", artifact=good_artifact(bid),
                          criteria_weights=weights)
    assert d.kind == "SETTLED"
    # locked 18.00 EUR; distribution = 90% (10% holdback held)
    assert d.detail["distribution"] == {"prov-cloud": 1620}
    assert d.detail["holdback_minor"] == 180
    assert d.detail["measured_score"] == pytest.approx(0.94)
    # excess: buyer paid only the cleared cost; the rest never left
    assert w.ex.buyer_balance_eur("buyer-1") == pytest.approx(1000.0 - 18.0)
    # holdback released only on a SECOND independent verification
    out = w.ex.release_holdback("bid-life", artifact=good_artifact(bid),
                                criteria_weights=weights)
    assert out["holdback_minor"] == 0
    assert out["distribution"] == {"prov-cloud": 1800}


def test_self_report_cannot_settle(tmp_path):
    w, bid = lifecycle_world(tmp_path)
    with pytest.raises(ExchangeError):
        w.ex.settle_on_self_report("bid-life", claimed_score=1.0)
    assert "SETTLED" not in kinds(w, "bid-life")


def test_partial_quality_no_release(tmp_path):
    # measured 0.70 < min 0.92 (and above any dispute floor):
    # governing expectation is NO release, payout == 0 — the relayed
    # suite's SETTLED_PARTIAL expectation is rejected against the
    # built instrument's rule.
    w, bid = lifecycle_world(tmp_path)
    art = {"artifact_digest": bid.effect_digest(),
           "criteria": {"correctness": 0.70, "coverage": 0.70}}
    d = w.ex.complete_job("bid-life", artifact=art,
                          criteria_weights={"correctness": 0.5,
                                            "coverage": 0.5})
    assert d.kind == "DISPUTE_HOLD"
    assert w.service.instrument_state("inst-bid-life") == "DELIVERED"
    assert "SETTLED" not in kinds(w, "bid-life")


def test_supplied_score_manipulation_ignored(tmp_path):
    # artifact claims 0.99; measured criteria give 0.50 -> verifier's
    # MEASURED score governs, so no settlement.
    w, bid = lifecycle_world(tmp_path)
    art = {"artifact_digest": bid.effect_digest(), "claimed_score": 0.99,
           "criteria": {"correctness": 0.50, "coverage": 0.50}}
    d = w.ex.complete_job("bid-life", artifact=art,
                          criteria_weights={"correctness": 0.5,
                                            "coverage": 0.5})
    assert d.kind == "DISPUTE_HOLD"
    assert d.detail["measured_score"] == pytest.approx(0.50)


def test_settle_twice_and_proof_reuse_rejected(tmp_path):
    w, bid = lifecycle_world(tmp_path)
    weights = {"correctness": 0.5, "coverage": 0.5}
    w.ex.complete_job("bid-life", artifact=good_artifact(bid),
                      criteria_weights=weights)
    assert "SETTLED" in kinds(w, "bid-life")
    # second settle attempt on the same bid: rejected and RECORDED
    receipt, sig, _ = w.verifier.verify(
        job=w.ex._load("jobs", "bid-life"), artifact=good_artifact(bid),
        criteria_weights=weights, min_quality=0.92)
    with pytest.raises(ExchangeError):
        w.ex.settle("bid-life", receipt=receipt, signature=sig)
    assert "SETTLE_REJECTED_REPLAY" in kinds(w, "bid-life")
    with pytest.raises(ExchangeError):
        w.ex.complete_job("bid-life", artifact=good_artifact(bid),
                          criteria_weights=weights)


def test_digest_mismatch_refunds_buyer(tmp_path):
    w, bid = lifecycle_world(tmp_path)
    art = {"artifact_digest": "0" * 64,
           "criteria": {"correctness": 0.99, "coverage": 0.99}}
    d = w.ex.complete_job("bid-life", artifact=art,
                          criteria_weights={"correctness": 0.5,
                                            "coverage": 0.5})
    assert d.kind == "REFUNDED"
    assert w.service.instrument_state("inst-bid-life") == "REFUNDED"
    assert w.ex.buyer_balance_eur("buyer-1") == pytest.approx(1000.0)


# ------------------------------------------------------------------ migration / hysteresis
def two_node_world(tmp_path, *, cloud_price=1.80, hydro_price=2.40,
                   hours=60.0, independent=False, completed=0.0,
                   checkpoint_size_gb=8.0):
    w = make_world(tmp_path)
    w.ex.compute_offer(offer(
        w, offer_id="off_cloud_h100", provider_id="prov-cloud",
        accelerator="H100", floor_price_eur_per_hour=cloud_price))
    w.ex.compute_offer(offer(
        w, offer_id="off_hydro_a100", provider_id="prov-hydro",
        accelerator="A100", floor_price_eur_per_hour=hydro_price,
        asset_class="depreciated_sunk", supports_checkpointing=True,
        energy_price_eur_per_kwh=0.02))
    fund(w, eur=1000.0, ref="src-mig")
    bid = Bid(bid_id="bid_cbs_batch_01", buyer_id="buyer-1",
              estimated_gpu_hours=hours, max_price_eur_per_gpu_hour=3.00,
              preemption_tolerant=True, expected_value_eur=900.0,
              independent_units=independent,
              checkpoint_interval_sec=600,
              checkpoint_size_gb=checkpoint_size_gb)
    w.ex.compute_bid(bid)
    w.ex.clear_market()
    if completed:
        w.ex.record_progress("bid_cbs_batch_01", completed_hours=completed)
    return w, bid


def test_client_fixture_assign_then_migrate(tmp_path):
    # Adopted relayed fixture: cloud EUR1.80 vs hydro EUR2.40 -> ASSIGN
    # cloud; hydro collapses to EUR0.10 -> MIGRATE, and the gain must
    # exceed friction + delta EXPLICITLY, not just carry the label.
    w, bid = two_node_world(tmp_path)
    job = w.ex._load("jobs", "bid_cbs_batch_01")
    assert job["offer_id"] == "off_cloud_h100"
    w.ex.update_offer_price("off_hydro_a100", floor_price=0.10)
    w.ex.clear_market()
    mig = [d for d in w.ex.decisions()
           if d["kind"] == "MIGRATE" and d["bid_id"] == "bid_cbs_batch_01"]
    assert len(mig) == 1
    det = mig[0]["detail"]
    assert det["gain_eur"] > det["friction_eur"] + det["delta_eur"]
    assert det["gain_eur"] > 50.0  # (1.975-0.508)*60 is far above friction
    # order book reflects the move, and survives a restart (persistent)
    ex2 = Exchange(w.tmp / "exchange.db", service=w.service,
                   boundary=w.boundary, proof_verifier=w.pv,
                   verifier=w.verifier)
    job2 = ex2._load("jobs", "bid_cbs_batch_01")
    assert job2["offer_id"] == "off_hydro_a100"
    assert ex2.decisions()  # decision log persisted too


def test_small_price_change_keeps_job(tmp_path):
    # Negative fixture: hydro drops only 2.40 -> 1.70. The friction-free
    # ratio guard may favour hydro, but the ABSOLUTE rule governs:
    # gain over the remaining 2h cannot cover friction + delta -> KEEP.
    w, bid = two_node_world(tmp_path, hours=2.0)
    w.ex.update_offer_price("off_hydro_a100", floor_price=1.70)
    w.ex.clear_market()
    keeps = [d for d in w.ex.decisions()
             if d["kind"] == "KEEP_HYSTERESIS"
             and d["bid_id"] == "bid_cbs_batch_01"]
    assert keeps
    det = keeps[-1]["detail"]
    assert det["gain_eur"] <= det["friction_eur"] + det["delta_eur"]
    assert w.ex._load("jobs", "bid_cbs_batch_01")["offer_id"] == \
        "off_cloud_h100"  # repriced without reallocating


def test_rules_disagree_absolute_governs(tmp_path):
    # Long remaining time + moderate price gap: the friction-free ratio
    # guard says "migrate" (>15% ICY gain) while the absolute gain is
    # still below friction+delta because checkpoint state is huge.
    # The absolute rule's outcome (KEEP) must win.
    w = make_world(tmp_path)
    w.ex.compute_offer(offer(
        w, offer_id="off_cloud_h100", provider_id="prov-cloud",
        accelerator="H100", floor_price_eur_per_hour=1.80))
    w.ex.compute_offer(offer(
        w, offer_id="off_hydro_a100", provider_id="prov-hydro",
        accelerator="A100", floor_price_eur_per_hour=2.40,
        supports_checkpointing=True, energy_price_eur_per_kwh=0.02))
    fund(w, eur=5000.0, ref="src-dis")
    bid = Bid(bid_id="bid-dis", buyer_id="buyer-1", estimated_gpu_hours=40,
              max_price_eur_per_gpu_hour=3.00, preemption_tolerant=True,
              expected_value_eur=200.0, checkpoint_interval_sec=3600,
              checkpoint_size_gb=400.0)  # huge state -> huge friction
    w.ex.compute_bid(bid)
    w.ex.clear_market()
    w.ex.update_offer_price("off_hydro_a100", floor_price=1.55)
    w.ex.clear_market()
    keeps = [d for d in w.ex.decisions()
             if d["kind"] == "KEEP_HYSTERESIS" and d["bid_id"] == "bid-dis"]
    assert keeps
    det = keeps[-1]["detail"]
    assert det["ratio_guard_ok"] is True           # ratio said migrate
    assert det["gain_eur"] <= det["threshold_eur"]  # absolute said keep
    assert w.ex._load("jobs", "bid-dis")["offer_id"] == "off_cloud_h100"


def test_blueprint_mvp_split(tmp_path):
    # Blueprint MVP: node A commercial EUR0.90 stable; node B surplus,
    # price table 1.20 -> 0.05, 30s shutdown notice; one interruptible
    # batch job of independent units with periodic checkpoints.
    w = make_world(tmp_path)
    w.ex.compute_offer(offer(
        w, offer_id="node-a", provider_id="prov-a", accelerator="H100",
        floor_price_eur_per_hour=0.90, preemption_notice_sec=0))
    w.ex.compute_offer(offer(
        w, offer_id="node-b", provider_id="prov-b", accelerator="A100",
        floor_price_eur_per_hour=1.20, preemption_notice_sec=30,
        supports_checkpointing=True, energy_price_eur_per_kwh=-0.02,
        asset_class="depreciated_sunk"))
    fund(w, eur=1000.0, ref="src-mvp")
    bid = Bid(bid_id="bid-mvp", buyer_id="buyer-1", estimated_gpu_hours=20,
              max_price_eur_per_gpu_hour=1.50, preemption_tolerant=True,
              independent_units=True, expected_value_eur=400.0,
              checkpoint_interval_sec=300, checkpoint_size_gb=4.0)
    w.ex.compute_bid(bid)
    w.ex.clear_market()
    assert w.ex._load("jobs", "bid-mvp")["offer_id"] == "node-a"
    w.ex.record_progress("bid-mvp", completed_hours=5.0)
    w.ex.update_offer_price("node-b", floor_price=0.05)
    w.ex.clear_market()
    kinds_mvp = kinds(w, "bid-mvp")
    assert "SPLIT" in kinds_mvp  # current unit finishes on A, rest to B
    cp = w.ex.checkpoint(bid_id="bid-mvp", offer_id="node-a")
    assert cp["checkpoint_hash"] and cp["bytes_written"] > 0


def test_continuous_loop_price_feed_no_thrash(tmp_path):
    # Adopted relayed fixture: hydro feed 2.40 -> 1.95 -> 1.70 -> 0.15
    # -> 0.05 -> 0.08 -> 2.20 -> 0.90, clearing every tick. With a large
    # checkpoint state (200 GB over a 100 Mbps link) friction is high:
    # the small moves (1.95, 1.70, and the way back at 2.20) all fail
    # the absolute test and produce KEEP; exactly one migration, at
    # the collapse to 0.15. No thrash.
    w, bid = two_node_world(tmp_path, hours=10.0, checkpoint_size_gb=200.0)
    feed = [2.40, 1.95, 1.70, 0.15, 0.05, 0.08, 2.20, 0.90]

    def on_tick(exchange, i):
        exchange.update_offer_price("off_hydro_a100",
                                    floor_price=feed[i], source="LIVE")
    w.ex.run_ticks(ticks=len(feed), on_tick=on_tick)
    mig = [d for d in w.ex.decisions() if d["kind"] in ("MIGRATE", "SPLIT")]
    assert len(mig) == 1
    assert any(d["kind"] == "KEEP_HYSTERESIS" for d in w.ex.decisions())


def test_fallback_price_marked_in_decisions(tmp_path):
    def boom(zone, day):
        raise RuntimeError("network down")
    q = fetch_spot_price("NO2", fetcher=boom)
    assert q.source == "FALLBACK" and "network down" in q.reason
    w, bid = two_node_world(tmp_path)
    price = node_price_eur_per_hour(q.price_eur_per_kwh, power_kw=0.40,
                                    margin_eur_per_hour=0.05)
    w.ex.update_offer_price("off_hydro_a100", floor_price=price,
                            source=q.source)
    # provenance reaches decisions by derivation from the offers they
    # consume — there is no round-level label to pass. The fallback
    # price is consumed here as the migration candidate, so FALLBACK
    # must be recorded on that comparison (price_source_candidate),
    # and no decision may carry a provenance the consumed prices do
    # not have (in particular, nothing may be stamped LIVE).
    w.ex.clear_market()
    ds = [d for d in w.ex.decisions() if d["kind"] != "REJECTED_OFFER"]
    assert any(d["detail"].get("price_source") == "FALLBACK"
               or d["detail"].get("price_source_candidate") == "FALLBACK"
               for d in ds)
    assert all(d["detail"].get("price_source") in
               ("PROVIDER_DECLARED", "FALLBACK", "NONE") for d in ds)


# ------------------------------------------------------------------ ICY fixtures
def test_icy_three_scenarios():
    # S1 normal power price (0.25 EUR/kWh), min quality 0.80
    s1 = {n: icy_for_strategy(n, power_price_eur_per_kwh=0.25,
                              value_eur=1000.0, base_hours=10.0,
                              min_quality=0.80)
          for n in ("new_h100_cloud", "sunk_a100", "local_small_cbs")}
    assert max(s1, key=lambda n: s1[n]["icy"]) == "new_h100_cloud"
    # S2 curtailed power (0.01 EUR/kWh): sunk A100 cost collapses
    s2 = {n: icy_for_strategy(n, power_price_eur_per_kwh=0.01,
                              value_eur=1000.0, base_hours=10.0,
                              min_quality=0.80)
          for n in ("new_h100_cloud", "sunk_a100", "local_small_cbs")}
    assert max(s2, key=lambda n: s2[n]["icy"]) == "sunk_a100"
    # S3 high precision: min DeltaC = 0.92 is a HARD GATE
    s3 = {n: icy_for_strategy(n, power_price_eur_per_kwh=0.01,
                              value_eur=1000.0, base_hours=10.0,
                              min_quality=0.92)
          for n in ("new_h100_cloud", "sunk_a100", "local_small_cbs")}
    assert s3["sunk_a100"]["gated_out"] is True
    assert s3["local_small_cbs"]["gated_out"] is True
    assert s3["new_h100_cloud"]["gated_out"] is False


# ------------------------------------------------------------------ baseline comparison
def test_clearing_beats_static_first_fit(tmp_path):
    # Three queued interruptible jobs; hydro collapses mid-run.
    # Baseline: static first-fit at t0 prices, never migrates.
    # Metric: total verified value / total economic cost (ICY terms).
    w = make_world(tmp_path)
    w.ex.compute_offer(offer(
        w, offer_id="off_cloud_h100", provider_id="prov-cloud",
        accelerator="H100", floor_price_eur_per_hour=1.80))
    w.ex.compute_offer(offer(
        w, offer_id="off_hydro_a100", provider_id="prov-hydro",
        accelerator="A100", floor_price_eur_per_hour=2.40,
        supports_checkpointing=True, energy_price_eur_per_kwh=0.02))
    fund(w, eur=5000.0, ref="src-base")
    jobs = [("job-1", 20.0, 200.0), ("job-2", 10.0, 120.0),
            ("job-3", 30.0, 300.0)]
    for jid, hours, value in jobs:
        w.ex.compute_bid(Bid(
            bid_id=jid, buyer_id="buyer-1", estimated_gpu_hours=hours,
            max_price_eur_per_gpu_hour=3.00, preemption_tolerant=True,
            expected_value_eur=value, checkpoint_interval_sec=600,
            checkpoint_size_gb=8.0))
    w.ex.clear_market()
    for jid, hours, _ in jobs:
        w.ex.record_progress(jid, completed_hours=hours / 2)
    w.ex.update_offer_price("off_hydro_a100", floor_price=0.10)
    w.ex.clear_market()
    # clearing cost: locked segment costs + migration friction incurred
    friction = sum(d["detail"].get("friction_eur", 0.0)
                   for d in w.ex.decisions()
                   if d["kind"] in ("MIGRATE", "SPLIT"))
    clearing_cost = sum(w.ex._load("jobs", j)["locked_cost_eur"]
                        for j, _, _ in jobs) + friction
    total_hours = sum(h for _, h, _ in jobs)
    baseline_cost = total_hours * 1.80  # all hours on cloud, no migration
    total_value = sum(v for _, _, v in jobs)
    assert total_value / clearing_cost > total_value / baseline_cost
    assert any(d["kind"] in ("MIGRATE", "SPLIT") for d in w.ex.decisions())
