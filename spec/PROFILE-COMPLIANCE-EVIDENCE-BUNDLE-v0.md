# Compliance Evidence Bundle Profile (genesis-compliance-evidence-bundle/0.1)

**Status:** profile of the existing core, REG-02 Step 5. **Date:** 2026-12-22.
**Core:** `genesis-record/0.2`, profile `code/0.2` (see `spec/SPEC-KODE-v0.md`). This document defines a **profile of that core**. It is **not a new format and not a new checker**: a bundle is an ordinary `genesis-record/0.2` record that additionally carries the `compliance_evidence_bundle` payload defined in §2, and it is checked by the existing `tools/verify_genesis.py` exactly as any other 0.2 record is checked. No checker change was needed or made for this profile.

## 1. Purpose and the non-conclusion rule (normative)

A compliance evidence bundle binds, in one checkable record, what was assessed, against which provision, on what evidence, with what verification result, and for how long that assessment stands.

> **Normative rule.** An assessment state in this profile describes **evidence support only**. It is **never a legal conformity conclusion** and it **never grants execution authority**. Conformity is a legal conclusion for a competent authority to make. Execution authority comes from a mandate or a permit (in the Genesis stack, a HEIMEL permit referenced from `mandate.authorisation`), never from an evidence bundle, an assessment state, or this profile. A reader who treats `SUPPORTED_BY_EVIDENCE` as "compliant" or as permission to act has misread the record, and the record says so in its own payload (`assessment.non_conclusion_rule`) and in its `limitations.not_proven` list.

## 2. Profile payload: `compliance_evidence_bundle`

| Payload field | Req | Content |
|---|---|---|
| `profile` | REQUIRED | `genesis-compliance-evidence-bundle/0.1` |
| `profile_of` | REQUIRED | `genesis-record/0.2` |
| `framework.name`, `framework.instrument` | REQUIRED | The framework and the instrument assessed against, named, not implied. |
| `framework.edition`, `framework.edition_ref` | REQUIRED | The **edition** of the framework or instrument, and a resolvable reference to that edition. An assessment against an unnamed edition is an assessment against nothing checkable. |
| `provision_refs[]` | REQUIRED, non-empty | Each: `provision` (the provision identifier as it appears in the named edition) and `title`. Every provision the control answers to, no others. |
| `control.control_id`, `control.statement`, `control.owner_role` | REQUIRED | The control being evidenced: its identifier, what it requires, and the role that owns it. |
| `evidence_requirement.requirement_id`, `evidence_requirement.statement`, `evidence_requirement.required_evidence_class` | REQUIRED | What evidence this control demands before any state above `UNASSESSED` may be recorded, and the evidence class that evidence must reach. |
| `evidence_refs[]` | REQUIRED, non-empty | Immutable evidence references. Each: `locator`, `target_digest` (`sha256:` of the exact evidence object), `about_digest` (digest of the artifact or object the evidence is about), `immutability`. A locator without a target digest is **not** an evidence reference in this profile: it can be repointed and falsifies nothing. |
| `verification_result.method`, `verification_result.result`, `verification_result.checked_target_digest`, `verification_result.independence` | REQUIRED | How the evidence was checked, the result, the exact target digest that was checked, and honestly whether the check was independent of the producer. A result that does not name the digest it checked binds to nothing. |
| `assessment.state` | REQUIRED | One of the six states in §3, and no other value. |
| `assessment.assessed_at`, `assessment.assessor`, `assessment.basis` | REQUIRED | When, by whom, and on what basis the state was recorded. |
| `assessment.non_conclusion_rule` | REQUIRED | The §1 rule, stated in the payload itself. |
| `validity.valid_from`, `validity.valid_until`, `validity.review_date`, `validity.review_trigger` | REQUIRED | The validity period and the review date. After `valid_until`, or at `review_date`, the state stands only as history until re-assessed. A re-qualification event (see `spec/PROFILE-REQUALIFICATION-EVENT-v0.md`) can invalidate it earlier. |

## 3. Assessment states (closed enum)

| State | Meaning (evidence support only) |
|---|---|
| `SUPPORTED_BY_EVIDENCE` | The evidence requirement is met by digest-bound evidence whose verification result names the same target digest. |
| `PARTIALLY_SUPPORTED` | Some required evidence is bound and verified; part is missing, stale, or bound to a different digest. The basis must name which part. |
| `GAP` | Required evidence is known to be absent. A gap is a finding, not a failure to look. |
| `NOT_APPLICABLE` | The provision does not apply to this control or target. The basis must say why. |
| `UNAVAILABLE` | Evidence may exist but could not be obtained or checked. Distinct from `GAP`: the record does not claim the evidence is absent. |
| `UNASSESSED` | No assessment has been made, or a prior assessment was invalidated (for example by a re-qualification event). The default state of every new bundle. |

No other state value is permitted. In particular there is no `COMPLIANT`, `CONFORMING`, `APPROVED`, or `AUTHORISED` state in this profile, by design (§1).

## 4. Mapping onto the eight genesis-record core fields (field by field)

Every payload field above lives in, or is bound by, the core record as follows. Nothing in this profile exists outside the eight core fields except the payload object itself, which the core fields cross-bind.

| Core field | What this profile puts there |
|---|---|
| `mandate` | The assessment mandate: `owner` is the bundle owner; `authorisation` states what authorised the assessment (and, per §1, is the only place authority can come from; the bundle grants none); `goal` names the framework edition, provision and control assessed; `constraints` carry the §1 non-conclusion rule and the no-new-format rule; `initiating_input` is the assessment request as given. |
| `artifact` | The controlled target the bundle is about: `repo`, `commit`, and `files[]` with `sha256`, `git_blob_sha1`, `size_bytes`. The first file's `sha256` is the bundle's principal target digest; `evidence_refs[].about_digest` and `verification_result.checked_target_digest` must name it (or a digest explicitly derived from it) or the bundle does not bind. |
| `genesis_trace` | How the assessment came to be: the mandate event, every material `rejection` (in particular any rejection of a stronger state than the evidence supports), and every `correction` (in particular any correction from a locator-only evidence reference to a digest-bound one), each under the core 0.2 delta rule. |
| `verification` | The check behind `verification_result`: `tests[]` (or the named check) with command and result, `rerun_instructions` a receiver can follow, and `known_limits[]` stating, among other things, that the verification does not establish legal conformity. The payload's `verification_result` is a summary of this block and must not claim more than it contains. |
| `effect` | `baseline`: the state before this bundle existed (no bundle, or the prior bundle and its state). `result`: the state now recorded and its validity period. `measurements[]` may carry counts (provisions assessed, gaps open) labelled by evidence class; a bundle claims no effect beyond the assessment it records. |
| `provenance` | Who and what produced the assessment: the assessor, any model or tool that assembled evidence, and the external sources (the framework edition text itself) that materially shaped it, each with its `assertion_class`. The framework edition named in the payload must appear here as an external source. |
| `value` | `documented_effect`: the checkable bundle now exists, at the state and validity stated. `not_produced[]` must include, verbatim in substance: no legal conformity conclusion, and no execution authority. Claimed compliance value does not belong here. |
| `signature` | The core adoption machinery, unchanged: `status` (`SIGNED` or `UNSIGNED_DRAFT`), `record_digest` over the whole record including the payload, and the adoption binding the artifact digest and the adoption-view digest. Signing a bundle adopts the **assessment record**; it does not sign a conformity conclusion into existence (§1). |

## 5. Worked example

One complete worked example record accompanies this profile:

- `example/compliance-evidence/genesis-compliance-evidence.json`, record `urn:uuid:3f7a1c90-5b2d-4e81-9a44-1c6d8e2b7051`, `UNSIGNED_DRAFT`, trace_assurance G1, artifact_verification V1.
- `example/compliance-evidence/genesis-compliance-evidence.adoption-view.md`, the adoption view whose SHA-256 is bound as `signature.adoption.view_digest` in that record.

The example binds one control (`CTRL-EX-01`, price provenance bound in the attested offer body, never upgraded) to one example provision (`Art. 1(1)` of an explicitly-labelled example instrument, 2026 edition), with two digest-bound evidence references (the artifact digest `2bee937f584128c71764c4965b7e0c3fb0e7f50366962205b3557d6dc9382762` and the test-file digest `006395dc1909ee501ee023b58c71f194380da350660eca74a95865c419125158`, both taken from this repository's existing worked example), a producer-carried verification result honestly labelled not independent (hence V1), assessment state `SUPPORTED_BY_EVIDENCE`, validity 2026-12-22 to 2027-06-22, review date 2027-06-22. The framework and provision are demonstration bindings; the digests, the record structure and the non-conclusion rule are real.

Check it with the existing checker, from the repository root:

```bash
python3 tools/verify_genesis.py example/compliance-evidence/genesis-compliance-evidence.json \
  --adoption-view example/compliance-evidence/genesis-compliance-evidence.adoption-view.md
# expected: exit 0; notes will state that artifact bytes, commit existence,
# defence object and in-toto expression were NOT CHECKED (not supplied)
```

Supplying `--artifact example/artifact/src/traxin/compute_exchange.py` additionally checks the artifact bytes against the bound digest, because the example binds the same artifact file as the repository's existing worked example.

## 6. What this profile refuses to be

Not a conformity certificate, not a permit, not a compliance score, and not a substitute for a competent authority's conclusion or for a HEIMEL permit. A bundle is evidence for a human or institutional decision, in exactly the sense the core limitation line states.

*Profile author: Framleis (Muse), under Njål Gaute Solland's REG-02 mandate, 2026-12-22. Worked example is an unsigned draft; no adoption is claimed.*

## 7. Profile validation

Conformance to this profile is checked by `tools/validate_genesis_profiles.py` (see `spec/PROFILE-VALIDATION-v0.md`), which validates the payload against the semantics declared in sections 2 to 4 above: required fields, the closed state enum, the digest binding rules and the non-conclusion requirements. Profile validation checks conformance to the profile, never the truth of the underlying claims; a passing record's assessment may still be wrong, and no legal conformity conclusion follows from a pass. First run (2026-12-22): the worked example in `example/compliance-evidence/` fails exactly one rule, the section 4 requirement that provenance name the framework edition; re-issuing that example record is recorded as an open item in `spec/PROFILE-VALIDATION-v0.md`.
