# Genesis

**Genesis = verifiable genesis provenance for an artifact** (Norwegian: *«verifiserbar tilblivelsesproveniens for et artefakt»*).

Genesis is not authorship detection, not copyright, and not an AI detector. It is a record format — with a checker — that binds the history of an artifact to the artifact itself, so that a receiver who was not present can afterwards reconstruct and verify how the artifact came to be.

The governing question:

> **How did this artifact come into being, under which mandate, through which decisions, with what verification, and with what documented effect?**

## Why

Work is increasingly produced with AI in the loop. Receivers — institutions, reviewers, collaborators — can see the finished artifact but not the process that produced it, so they judge the surface: the form the work arrived in. Genesis exists to make the process itself visible and checkable, so that **the object is judged, not the form it arrived in**. The mechanism demands honesty from the steering hand; it does not demand less AI use — rather the opposite. What it demands is that the human involvement that did occur is shown, bound as evidence, and left open to later verification.

The essence, in the owner's words (Njål Gaute Solland, 2026-12-20):

> «Et verifiserbart artefakt beviser ikke ærlighet. Det gjør det utleverte arbeidet etterprøvbart, med sine begrensninger synlige, og det er nettopp det som kan kreves og kontrolleres.»

Recordet gjør det utleverte arbeidet uavhengig etterprøvbart. Det beviser ikke at utleveringen er fullstendig, at bidragsyterne var ærlige, eller at innholdet er sant. (The record makes the disclosed work independently checkable. It does not prove that the disclosure is complete, that the contributors were honest, or that the content is true.)

**Correction, 2026-12-20 (njål):** The essence line originally claimed that a verifiable artifact proves honesty. That claim is withdrawn. A signed and anchored record can still contain deliberate omissions and false statements. Genesis does not prove honesty; it makes disclosed work independently checkable, with its limitations visible.

## The four goals

1. **Visibility** — make the human's involvement, thought process, and iterations with the AI visible.
2. **Evidence** — secure that visibility in a form that constitutes evidence: exact digests, a hash-linked steering trace, anchored timestamps.
3. **Independent verification** — independent parties must be able to verify the record themselves, with a checker they can run.
4. **Open after-the-fact checkability** — the verification must stay open and repeatable over time; nothing in the chain may depend on the producer's say-so.

## What a Genesis record binds

A record (schema `genesis-record/0.2`, code profile) binds eight fields to one exact artifact digest:

- `mandate` — owner, authorisation, goal, constraints: the initiating thought.
- `artifact` — repository, commit, files, dependencies, digests.
- `genesis_trace` — the material choices, rejected alternatives, and steering interventions, hash-linked in order; every code-affecting material event carries a structured `artifact_delta` (before state → causal delta → after state), or is explicitly marked as having no artifact effect.
- `verification` — tests, reruns, adversarial tests, signed receipts, independent replication.
- `effect` — baseline → result, with measurements (simulation and Monte Carlo where relevant).
- `provenance` — the models, humans, tools, and external sources that actually contributed.
- `value` — the documented produced effect, not claimed value.
- `signature` — a hash/signature over the record itself, including a separate, signed **adoption**: a named human reviews the rendered adoption view and adopts exactly that version of the artifact as their contribution.

The record does not contain the truth. It points to evidence that can falsify it: the commit exists or it does not, the test re-runs green or it does not, the receipt verifies or it does not, the baseline reconstructs or it does not.

## Three dimensions, never blended

Every record reports three separate dimensions. They are never averaged into one score:

- `trace_assurance` **G0–G4** — how the steering trace was captured and anchored (G0 pure declaration … G3 contemporaneous capture with external anchoring during the work … G4 independently generated evidence at occurrence time).
- `artifact_verification` **V0–V4** — how the artifact itself was verified (V0 none … V2 bound and re-run … V4 independent replication).
- `defence` — a separate, digest-bound object (`NOT_REQUESTED | AVAILABLE | PASSED | FAILED`): whether the adopter has been directly challenged to explain and defend the material choices. Defence is never part of trace assurance.

Every record carries a fixed limitation line. For a signed record it reads:

> *This record verifies the integrity of a disclosed steering trace and a signed adoption of the identified artifact. It does not by itself verify depth of thought, factual correctness, or comprehension. Comprehension may be tested through the linked defence process.*

No G-level, including G4, is evidence of understanding. A record can verify artifact binding, signature, trace-chain integrity, and anchored existence-by-time. It can never prove depth of thought, truth of content, absence of undisclosed contributors, or legal authorship.

## Where Genesis sits

Genesis is a semantic layer over existing provenance standards, not a new cryptographic stack: Git / OmniBOR for content identity, in-toto / SLSA for build attestation, Sigstore for signing, SCITT / Rekor for transparency, and the Genesis predicate (`https://reht.dev/attestations/genesis/v0`) for the layer those standards do not cover — mandate, rejected choices, steering, verification, and effect. The specification discusses the neighbours and their gaps in detail.

## Repository layout

- `spec/` — `SPEC-KODE-v0.md`, the Genesis 0.2 specification for the code profile (record format, assurance scales, capture, adoption), and `MEKANISME.md`, the adoption-mechanism proposal: how adoption can be made low-friction and maximally verifiable afterwards (GitHub identity, a JustTP-style receiver, external anchoring — written in Norwegian).
- `example/` — a complete, signed, independently verified worked example: the Genesis Capture pilot record, its in-toto form, defence object, rendered adoption view, checker output, and the artifact bytes themselves, so the example is self-contained and publicly re-checkable.
- `tools/` — `verify_genesis.py` (the checker), `render_adoption_view.py` (deterministic adoption-view renderer), and `genesis_capture.py` (prospective capture: mandate first, decision checkpoints with before/after digests while the work happens).

## Verify the worked example

```bash
cd example
python3 ../tools/verify_genesis.py genesis-provider-declared.json \
  --artifact artifact/src/traxin/compute_exchange.py \
  --intoto genesis-provider-declared.intoto.json \
  --defence genesis-provider-declared.defence.json \
  --adoption-view genesis-provider-declared.adoption-view.md
# expected: exit 0 — trace_assurance G3, artifact_verification V2, defence NOT_REQUESTED, signature SIGNED
sha256sum artifact/src/traxin/compute_exchange.py
# expected: 2bee937f584128c71764c4965b7e0c3fb0e7f50366962205b3557d6dc9382762 (the digest bound in the record)
```

See `example/README.md` for what the example does and does not claim, including its stated relaxations.

## Status

Genesis 0.2, code profile first. The worked example reached trace_assurance G3 in a prospective capture pilot and has been independently re-verified end to end; G4 (independent anchoring at occurrence time) is not yet claimed by any record here. Genesis is developed by REHT Research Group.

## License

Apache-2.0. See `LICENSE`.

Users of the standard are also asked, on scout's honour, to keep the three laws in `SCOUTS-HONOR.md`. The honour code is not legally binding and does not change or restrict this license. Genesis cannot prove honesty, so it asks for it instead.
