# Worked example — the Genesis Capture pilot record (SIGNED, G3 / V2)

This directory is a complete, self-contained Genesis record package: the record, its in-toto form, its defence object, its rendered adoption view, the checker output, and the artifact bytes the record is about. Anyone can re-run the verification from these files alone.

## The job

The pilot was the first prospective Genesis Capture run: instead of reconstructing a record after the fact, the mandate was locked and anchored **before** the first code change, and each material decision was captured — before digest, decision, change, after digest, bound diff, test receipt — and hash-linked into the trace before the next material decision.

The code job itself was small and real: implement the `PROVIDER_DECLARED` price-provenance flag in a compute/intelligence clearing engine (`compute_exchange.py`). Before the pilot, the flag existed only as documentation; prices carried a provenance label that could be upgraded by caller-supplied arguments, intake claims, round-level labels, or unlabelled updates. The pilot made provenance a property of the attested offer itself, with intake failing closed on claims a provider cannot make.

Four material decisions were captured (see the trace in the record): provenance attaches to the offer inside the attested body (D1); provider self-claims of feed-issued provenance are rejected at intake (D2); decisions derive provenance from the offers they consume, and the blanket round-level label was deleted (D3); price updates re-stamp provenance atomically and degrade, never upgrade, when unlabelled (D4). The change merged as PR #112 in the artifact's home repository; the full test suite at the final state is 29 tests (17 pre-existing + 12 new), all passing.

## The record's status — three dimensions, never blended

- `trace_assurance`: **G3** — contemporaneous capture, externally anchored during the work (mandate and each decision checkpoint were pushed to a dedicated checkpoint branch with independent remote timestamps before the result existed).
- `artifact_verification`: **V2** — bound and re-run: the suites are bound to the exact merged artifact digest and were re-run against the merged bytes; the record package has additionally been re-verified end to end by an independent checker pass.
- `defence`: **NOT_REQUESTED** — a separate object (`genesis-provider-declared.defence.json`); no G-level is evidence of understanding, and none is claimed here.
- `signature`: **SIGNED** — the adopter reviewed the rendered adoption view and adopted this exact record by email from his own domain address on 2026-12-19 (Europe/Oslo). The adoption evidence object in the record carries the message ID and a digest of the exact message body; its `dkim_status` is recorded honestly as `not_confirmed_from_delivered_copy`, and the identity assurance is `account_bound` (domain address), not a personal cryptographic key.

## Files

- `genesis-provider-declared.json` — the record (`genesis-record/0.2`, profile `code/0.2`).
- `genesis-provider-declared.intoto.json` — the same record as an in-toto statement, predicate type `https://reht.dev/attestations/genesis/v0`.
- `genesis-provider-declared.defence.json` — the separate defence object (status `NOT_REQUESTED`).
- `genesis-provider-declared.adoption-view.md` — the deterministic adoption view the adopter reviewed and adopted; its digest is bound in the record's signature block.
- `checker-output.txt` — the checker's output for this package.
- `artifact/` — the artifact bytes, at the paths the record binds: `src/traxin/compute_exchange.py` (SHA-256 `2bee937f584128c71764c4965b7e0c3fb0e7f50366962205b3557d6dc9382762`), `tests/test_provider_declared.py`, `tests/test_compute_exchange.py`.

## Verify it yourself

```bash
python3 ../tools/verify_genesis.py genesis-provider-declared.json \
  --artifact artifact/src/traxin/compute_exchange.py \
  --intoto genesis-provider-declared.intoto.json \
  --defence genesis-provider-declared.defence.json \
  --adoption-view genesis-provider-declared.adoption-view.md
# expected: exit 0
```

The checker run above is the self-contained verification: it re-checks the record's structure, digests, hash chain, delta bindings, adoption view, and limitation line against the included artifact bytes. The two test suites under `artifact/tests/` are included as the record-bound evidence files; executing them requires the artifact's full home-repository package (the engine is one module of a larger package), so they are not runnable from this example alone. Their results are bound in the record's `verification` block with re-run instructions, and the suites were re-run green (29 passed) against the merged bytes in the home repository, including in an independent verification pass over this record package.

## Honest notes

- The canonical artifact lives in a **private** repository (the record's `artifact` block names it and its merge commit, `c4a3a203c7053e7491bfec17272df086a3034bad`). The copy under `artifact/` here is byte-identical to the bytes at that commit — that is checkable by hashing it against the digests bound in the record, which is the point of including it. The record's artifact title uses the working title current when the pilot ran.
- The record is reproduced **byte-for-byte**, including its own internal references; it is a signed evidence object, and editing it would break the very digests it exists to bind.
- Checkpoint anchoring was realised as a dedicated branch, not as literal `refs/genesis/*` refs; the anchoring property (immutable objects with independent remote timestamps, created before the result was known) is what G3 claims, and it holds.
- **G4 is not claimed.** The anchors are producer-authored and producer-pushed; no independent party generated evidence at occurrence time.
- The merge event (ev-06) was appended at finalisation from the merge record, and the record says so.
- The record proves the trace existed, in this order, before the result was known, and that the named adopter adopted exactly this artifact. It does not prove the decisions were wise, that any contributor understood deeply, or anything about legal authorship — see the record's own `limitations` block, which is part of the record, not fine print.
