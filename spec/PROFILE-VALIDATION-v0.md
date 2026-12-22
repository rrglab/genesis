# Profile Validation for the REG-02 Profiles (v0)

**Status:** validation layer for the two REG-02 profiles. **Date:** 2026-12-22.
**Tool:** `tools/validate_genesis_profiles.py`. **Tests:** `tools/test_validate_genesis_profiles.py`.
**Profiles covered:** `spec/PROFILE-COMPLIANCE-EVIDENCE-BUNDLE-v0.md` and `spec/PROFILE-REQUALIFICATION-EVENT-v0.md`.

## 1. Why this exists

`tools/verify_genesis.py` checks a `genesis-record/0.2` record for internal consistency: structure, digests and chain. It does not check that a record carrying a profile payload conforms to that profile. A record could pass the core checker while its `compliance_evidence_bundle` payload names a state outside the profile's closed enum, binds its verification result to a digest no evidence reference carries, or drops the non-conclusion rule. Profile validation closes that gap: it validates each record against its own profile's declared semantics.

## 2. What is checked

For the **compliance evidence bundle** profile: the exact profile identifiers; the required framework, control and evidence-requirement fields; non-empty `provision_refs` with provision and title; non-empty `evidence_refs` in which every reference carries a `sha256:` target digest and an about digest (a locator without a target digest is not an evidence reference in this profile); the closed six-state assessment enum, with no `COMPLIANT`, `CONFORMING`, `APPROVED` or `AUTHORISED` value; the cross-field binding rules the profile states (the verification result must name a digest that is the artifact principal digest or an evidence reference digest; a `SUPPORTED_BY_EVIDENCE` state additionally requires the checked digest to be an evidence target digest and at least one evidence reference to be about the artifact principal digest); the payload's own non-conclusion rule, which must state in substance that the state is not a legal conformity conclusion and grants no execution authority; the validity block and its date ordering; and the section 4 core mappings that are mechanically checkable (`value.not_produced` carrying the two non-conclusions; provenance naming the framework edition as an external source).

For the **re-qualification event** profile: the exact profile identifiers; the closed two-value trigger set; the per-trigger digest rules (a registered-edition change requires the change record digest and null target digests; a target digest change requires both digests, different from each other, a target reference, a null change record digest with a note saying why); non-empty affected controls and assessments, with at least one affected provision reference for an edition-change trigger; the fixed invalidation outcome (`UNASSESSED`, `UNKNOWN`, and nothing else); the effective-at rule (equal to detection time, or a note saying why not); the re-qualification task present, `OPEN` at creation, with a completion rule that requires new evidence bound to the new state; the payload's non-authority rule; the section 4 binding that, for a digest trigger, the record's artifact is the target after the change; and the `value.not_produced` non-productions. When the affected bundle record is supplied (`--bundle`), three cross-record rules are also checked: the event's affected controls include the bundle's control, its affected provision references match provisions the bundle references, and its affected assessments reference the bundle's record.

## 3. The honesty bound (normative)

> Profile validation checks **conformance to the profile**, never the **truth** of the underlying claims. A record that passes conforms to its profile's declared semantics in the fields and bindings above. Its assessment may still be wrong about the world, its evidence may still be incomplete or misleading, and no legal conformity conclusion and no execution authority follows from a pass. A failure is likewise a statement about the record, not about the truth of what the record describes.

This is the core checker's own bound, applied one layer up, and the tool prints it on every run.

## 4. First run, and a finding it produced

Run on 2026-12-22 against the two worked examples shipped with the profiles:

- The re-qualification event example **conforms**, including the cross-record rules against the bundle example.
- The compliance evidence bundle example **fails exactly one rule**: its `provenance` does not name the framework edition as an external source, which its own profile requires in section 4. Every other rule passes. The remaining fix is to re-issue that example record with the edition named in provenance and fresh core digests and adoption binding; editing the record in place would break the digests the core checker verifies, so the fix is a re-issue, recorded here as an open item rather than performed silently.
- Thirteen mutated negative cases (six bundle, six event, one cross-record) each fail, naming the rule they break. The suite in `tools/test_validate_genesis_profiles.py` asserts all of the above and passes.

*Validation layer author: Framleis (Muse), under Njål Gaute Solland's REG-02 mandate, 2026-12-22. No record was signed or adopted by this work.*
