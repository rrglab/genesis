# Adoption view — Genesis record (genesis-record/0.2)

Record: urn:uuid:7c9d2e51-3a4b-4f6e-9d1a-2b5c8e0a41f3
This view is rendered deterministically from the Genesis record by render_adoption_view.py. It is the exact view the adopter approves; the adoption signature binds this view's digest together with the artifact digest.

## Mandate
Owner: Njål Gaute Solland
Authorisation: Njål's instruction of 2026-12-19 16:07 CET: build Genesis Capture v0 (prospective capture, not a record 0.3) and run its first pilot on the already-named Exchange gap — GAPS.md G10, the PROVIDER_DECLARED price-provenance flag that exists only as a document. Executed by Framleis (Muse) as coordinator/builder under njål's standing mandate. No external contact, no spend, no production deployment; the adoption of any resulting Genesis record remains njål's own act and is NOT part of this authorisation.
Goal: Implement PROVIDER_DECLARED price provenance in the Exchange engine (nsolland/traxin, src/traxin/compute_exchange.py) end to end: prices from non-Norwegian-feed providers carry the PROVIDER_DECLARED flag from the offer into every clearing decision taken on them, and a provider-declared price is never silently upgraded to LIVE. The pilot simultaneously tests Genesis Capture: mandate before build, material decisions checkpointed with real before/after bindings while the work happens, test receipts bound at intermediate states, checkpoint roots anchored externally (GitHub) before the result is known.
Constraints:
- DESIGN.md rules already locked govern: price provenance propagates into decisions; a declared price is never upgraded; verification measures, never accepts a supplied score; settlement only on verified PASS (unchanged by this work).
- Fail closed: an unverifiable provenance claim is rejected or degrades to the weakest claim (PROVIDER_DECLARED), never upgraded by default, by silence, or by a caller-supplied blanket label.
- Simulated market only: no real counterparties, no real offers, no real money; no deployment of the engine as a service.
- The existing 17-test mechanism suite must stay green; a test may be changed only where it encodes the blanket-label behaviour this pilot exists to remove, and each such change is recorded in the trace.
- Pilot acceptance (njål, 2026-12-19 16:07 CET): at least 3 genuine decisive/substantial steering decisions; 0 documentary_record deltas for code-affecting material events; capture during the work, not after; final record at least G2, target G3 via GitHub anchoring; artifact_verification measured separately on the V-scale; defence separate. If fewer than 3 genuine material decisions arise, stop and report instead of manufacturing decisions.
- No steering theatre: decisions recorded in the trace must be real decision points with real alternatives, resolved by the conservative, spec-consistent option under the locked DESIGN.md rules.

## Artifact
Title: VALO Compute & Intelligence Exchange — PROVIDER_DECLARED price provenance (compute_exchange.py)
Repo: nsolland/traxin
Commit: c4a3a203c7053e7491bfec17272df086a3034bad
Files:
- src/traxin/compute_exchange.py — sha256 2bee937f584128c71764c4965b7e0c3fb0e7f50366962205b3557d6dc9382762 — git blob becb074dd4ff9eddda4c8458a4c0ea9735128ea6
- tests/test_provider_declared.py — sha256 006395dc1909ee501ee023b58c71f194380da350660eca74a95865c419125158 — git blob 549a92d59b1997e53fcf0e99863904bfd5f5605f
- tests/test_compute_exchange.py — sha256 e82b442a69c5cc3682cfd8ef096a2d467c6233779f42e75ed498627449a31af9 — git blob 9c3ab89213ca6372d3b34b7bb8a51ebbfb7e722a

## Decisive choices
- ev-02 [decision, decisive] Decision 1: price provenance attaches to the OFFER, inside the attested body. Offer gains price_provenance (default PROVIDER_DECLARED, the weakest claim) and price_source_ref; both are part of public_dict() and therefore bound into the offer digest the issuer attests — provenance can no more be altered after attestation than the price itself.
- ev-03 [rejection, decisive] Decision 2 (rejection): a provider submission claiming LIVE or FALLBACK provenance is REJECTED at intake, and an unknown provenance is rejected with it. The permissive alternative — accept the claim and record it — was rejected: LIVE/FALLBACK assert facts about REHT's own feed (it answered, or it failed with a reason) that a provider cannot issue and the exchange cannot verify from a submission.
- ev-04 [correction, decisive] Decision 3 (correction): clearing decisions no longer carry a caller-supplied blanket price_source, and _decide no longer defaults to LIVE. Each decision records the provenance of the prices it actually consumed, derived from the offers involved: ASSIGN/HOLD_INSUFFICIENT_ESCROW take the winning offer's provenance (plus its price_source_ref when named); MIGRATE/SPLIT/KEEP record the current offer's provenance and the candidate's as price_source_candidate; RESERVE/SETTLED/REFUNDED/DISPUTE_HOLD take the job's offer provenance; a decision that consumed no price (HOLD with no feasible offer) records NONE. clear_market's price_source parameter is removed.

## Most important rejections
- ev-03 [rejection, decisive] Decision 2 (rejection): a provider submission claiming LIVE or FALLBACK provenance is REJECTED at intake, and an unknown provenance is rejected with it. The permissive alternative — accept the claim and record it — was rejected: LIVE/FALLBACK assert facts about REHT's own feed (it answered, or it failed with a reason) that a provider cannot issue and the exchange cannot verify from a submission.

## Verification
- provider-declared provenance suite: 12/12 passed, 0 failed — command: python -m pytest tests/test_provider_declared.py -q
- compute_exchange mechanism suite (existing): 17/17 passed, 0 failed — command: python -m pytest tests/test_compute_exchange.py -q
- Artifact verification level: V2 — bound_and_rerun: the suites are bound to the exact merged artifact (SHA-256 2bee937f584128c71764c4965b7e0c3fb0e7f50366962205b3557d6dc9382762) and were re-run in a fresh process against the merged bytes read back from GitHub main: 29 passed. Not V3: no verifier independent of the producer applied its own checks to the artifact's claims (the verify_genesis run validates this record, not the artifact).
- Trace assurance level: G3 (anchoring/contemporaneity of the trace only; never evidence of understanding)

## Limitations
This record verifies the integrity of a disclosed steering trace and a signed adoption of the identified artifact. It does not by itself verify depth of thought, factual correctness, or comprehension. Comprehension may be tested through the linked defence process.
Denne posten verifiserer integriteten til et fremlagt styringsspor og en signert adopsjon av det identifiserte artefaktet. Den verifiserer ikke alene tankedybde, faktisk korrekthet eller forståelse. Forståelse kan prøves gjennom den tilknyttede forsvarsprosessen.
Not proven by this record:
- Depth of thought or comprehension by any contributor (testable only by direct defence).
- That the named source behind any PROVIDER_DECLARED price is real or accurate — the flag attests the claim class, never the source.
- That no steering happened outside the captured channels: observation_coverage states what was captured (this session, the checkpoint branch, the test runs) and the known unobserved channels; the builder's internal reasoning between checkpoints is not captured.
- Legal authorship or copyright in any jurisdiction.
- That G3 anchoring proves the decisions were wise — it proves the trace existed, in this order, before the result was known. Judgment is assessed by reading the decisions, or by defence.

## Contributors
- human — Njål Gaute Solland — mandate (Capture v0 + pilot instruction, locked DESIGN rules); adoption by email (2026-12-19 17:25:43 Europe/Oslo)
- model — Framleis (Muse), coordinator/builder — capture operation, decision checkpoints, implementation, tests, record assembly
- tool — GitHub (nsolland/traxin) — checkpoint anchoring, PR record
- tool — pytest — test execution
