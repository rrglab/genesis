# Re-qualification Event Profile (genesis-requalification-event/0.1)

**Status:** profile of the existing core, REG-02 Step 5. **Date:** 2026-12-22.
**Core:** `genesis-record/0.2`, profile `code/0.2` (see `spec/SPEC-KODE-v0.md`). This document defines a **profile of that core**. It is **not a new format and not a new checker**: a re-qualification event is an ordinary `genesis-record/0.2` record that additionally carries the `requalification_event` payload defined in §2, and it is checked by the existing `tools/verify_genesis.py` exactly as any other 0.2 record is checked. No checker change was needed or made for this profile. Its natural companion is `spec/PROFILE-COMPLIANCE-EVIDENCE-BUNDLE-v0.md`, whose assessment states this profile invalidates.

## 1. Purpose

A qualification is a claim about an exact thing: an exact edition of a framework or instrument, or an exact digest of a controlled system. When that exact thing changes, the claim does not quietly transfer to the new thing. This profile makes the consequence a bound, checkable event instead of a later editorial discovery:

> On a trigger (§2), every affected assessment moves to **`UNASSESSED`** and every affected qualification moves to **`UNKNOWN`**, effective at the event, and a **re-qualification task** is created in the same record. The prior state is preserved as history in the affected bundle; it is never carried over as if it still stood, and it is never silently deleted.

This event grants **no execution authority** and makes **no legal conformity conclusion**. It only invalidates and creates a task.

## 2. Profile payload: `requalification_event`

| Payload field | Req | Content |
|---|---|---|
| `profile` | REQUIRED | `genesis-requalification-event/0.1` |
| `profile_of` | REQUIRED | `genesis-record/0.2` |
| `trigger.type` | REQUIRED | Exactly one of the two trigger types in §3: `registered_edition_change` or `controlled_system_target_digest_change`. |
| `trigger.detected_at` | REQUIRED | When the change was detected and this event was recorded. Invalidation is effective from this time (`invalidation.effective_at`, which must equal it unless the payload says why not). |
| `trigger.change_record_digest` | REQUIRED for `registered_edition_change`, otherwise `null` with `change_record_note` saying why | `sha256:` digest of the change record that registers the edition change. The change record must touch at least one provision referenced by an affected assessment; a change record that touches no referenced provision is not a trigger under this profile. |
| `trigger.old_target_digest`, `trigger.new_target_digest` | REQUIRED for `controlled_system_target_digest_change`, otherwise `null` | **Both** digests. Binding only the new digest would make the change itself unfalsifiable: a receiver must be able to check what the target was and what it became. |
| `trigger.target_ref` | REQUIRED for the digest trigger | The controlled system or artifact the digests are digests of. |
| `affected.controls[]` | REQUIRED, non-empty | Control identifiers whose assessments or qualifications are affected. |
| `affected.assessments[]` | REQUIRED, non-empty | Record identifiers of the affected compliance evidence bundles (or other assessment records). |
| `affected.provision_refs[]` | REQUIRED | The provision references, in the affected assessments, that the trigger touches. For an edition-change trigger, at least one entry is REQUIRED and must appear in the change record. |
| `invalidation.assessment_state_after` | REQUIRED | `UNASSESSED`. No other value is permitted in this profile. |
| `invalidation.qualification_after` | REQUIRED | `UNKNOWN`. No other value is permitted in this profile. |
| `invalidation.effective_at`, `invalidation.rule` | REQUIRED | When invalidation takes effect, and the rule restated: the prior state stands only as history until a re-qualification task completes with new evidence bound to the new edition or the new target digest. |
| `requalification_task.task_id`, `requalification_task.title`, `requalification_task.created_at`, `requalification_task.status`, `requalification_task.completion_rule` | REQUIRED | The task this event creates. `status` is `OPEN` at creation. The completion rule must require new evidence bound to the new state (new edition, or new target digest); re-using the invalidated evidence to close the task is a profile violation. |
| `non_authority_rule` | REQUIRED | The §1 rule, stated in the payload itself: this event grants no execution authority and makes no legal conformity conclusion. |

## 3. Trigger types (closed set)

| Type | Fires when | Digest binding |
|---|---|---|
| `registered_edition_change` | A registered change record for the framework or instrument edition changes text that touches a provision referenced by an affected assessment. | `change_record_digest` REQUIRED. Old/new target digests are `null`. |
| `controlled_system_target_digest_change` | The digest of the controlled system (the target an assessment was assessed against) changes. | `old_target_digest` and `new_target_digest` both REQUIRED and must differ. A record whose two digests are equal records no change and is not a trigger. |

No other trigger type exists in this profile. In particular, the mere passage of time is not a trigger here: expiry and review dates are handled by the bundle profile's `validity` block, although a review may of course discover a change and then record it as one of the two triggers above.

## 4. Mapping onto the eight genesis-record core fields (field by field)

| Core field | What this profile puts there |
|---|---|
| `mandate` | The mandate under which invalidation is recorded: `owner`; `authorisation` (what authorised recording the event; invalidation itself needs no one's permission to be true, and this field grants no execution authority); `goal` naming the trigger, the affected controls and the invalidation outcome; `constraints` carrying the automatic-invalidation rule and the no-carry-over rule. |
| `artifact` | The controlled target **after** the change, where the trigger is a digest change: `files[0].sha256` is `new_target_digest` without its `sha256:` prefix, so the core adoption binding and the payload cannot disagree. For an edition-change trigger, `artifact` is the affected controlled target as last bound, and the payload binds the change record instead. |
| `genesis_trace` | The event's own steering history: the mandate event, every material `rejection` (in particular any rejection of letting the prior state stand until review), and every `correction` (in particular any correction from a one-sided digest binding to the two-sided binding §2 requires), each under the core 0.2 delta rule. The trigger itself is payload content; the trace records the decisions taken about it. |
| `verification` | How the trigger was checked: for a digest trigger, the recomputation or comparison of both digests against the target at the two states, with `rerun_instructions` a receiver can follow; for an edition trigger, the check that the change record digest matches the registered change record and that it touches a referenced provision. `known_limits[]` states what was not checked (for example, that no re-qualification has yet been performed). |
| `effect` | `baseline`: the affected assessment state and qualification **before** the event, bound to the old edition or old digest. `result`: `UNASSESSED` / `UNKNOWN`, the task created, and its identifier. The measured effect of this record is a distance **increase** honestly recorded: a claim that stood no longer stands. |
| `provenance` | Who or what detected the change and assembled the event: the detecting system or person, any model or tool, and the change record or repository state as an external source, each with its `assertion_class`. A digest reported by the system that produced the change is `subject_declared` at best unless independently recomputed, and the record must say which. |
| `value` | `documented_effect`: the invalidation and the task now exist as a bound record a receiver can check. `not_produced[]` must include, verbatim in substance: no re-qualification (the task is `OPEN` until its completion rule is met), no legal conformity conclusion, and no execution authority. |
| `signature` | The core adoption machinery, unchanged: `status`, `record_digest` over the whole record including the payload, and the adoption binding the artifact digest (for a digest trigger, therefore the **new** target digest) and the adoption-view digest. Signing this record adopts the invalidation event; it does not re-qualify anything. |

## 5. Worked example

One complete worked example record accompanies this profile:

- `example/requalification-event/genesis-requalification-event.json`, record `urn:uuid:8d4e6b27-1f09-4c53-b6a8-5e9f0d3a9246`, `UNSIGNED_DRAFT`, trace_assurance G1, artifact_verification V1.
- `example/requalification-event/genesis-requalification-event.adoption-view.md`, the adoption view whose SHA-256 is bound as `signature.adoption.view_digest` in that record.

The example uses the digest-change trigger with two real digests of the same file, both taken from this repository's existing worked example (`example/genesis-provider-declared.json`, trace events ev-02 to ev-06): old target digest `2b356c67c8ef6e36a345c4a809e884401cc8b795c1415674a0d16815ec096586` (base state of `src/traxin/compute_exchange.py`) and new target digest `2bee937f584128c71764c4965b7e0c3fb0e7f50366962205b3557d6dc9382762` (the same file at merge commit `c4a3a203c7053e7491bfec17272df086a3034bad`). Affected: control `CTRL-EX-01` and the compliance evidence bundle worked example (`urn:uuid:3f7a1c90-5b2d-4e81-9a44-1c6d8e2b7051`). Outcome: assessment `UNASSESSED`, qualification `UNKNOWN`, re-qualification task `REQUAL-EX-01` created with status `OPEN`. The payload's `change_record_digest` is `null` with a note, exactly as §2 requires for this trigger type, and the same section states the binding the other trigger type requires instead.

Check it with the existing checker, from the repository root:

```bash
python3 tools/verify_genesis.py example/requalification-event/genesis-requalification-event.json \
  --adoption-view example/requalification-event/genesis-requalification-event.adoption-view.md
# expected: exit 0; notes will state that artifact bytes, commit existence,
# defence object and in-toto expression were NOT CHECKED (not supplied)
```

Supplying `--artifact example/artifact/src/traxin/compute_exchange.py` additionally checks the artifact bytes against the new target digest, because for a digest trigger `artifact.files[0]` is the target after the change (§4).

## 6. What this profile refuses to be

Not a re-qualification, not a waiver, and not a grace period. This profile exists to make a stale claim stop standing. It does not decide whether the new edition or the new digest is better, worse, or conforming; it records that the old claim no longer binds to the thing it was made about, and it creates the task that can earn a new claim.

*Profile author: Framleis (Muse), under Njål Gaute Solland's REG-02 mandate, 2026-12-22. Worked example is an unsigned draft; no adoption is claimed.*

## 7. Profile validation

Conformance to this profile is checked by `tools/validate_genesis_profiles.py` (see `spec/PROFILE-VALIDATION-v0.md`), which validates the payload against the semantics declared in sections 2 to 4 above: the closed trigger set, the per-trigger digest rules, the fixed invalidation outcome, the task-at-creation state and, when the affected bundle record is supplied, the cross-record bindings. Profile validation checks conformance to the profile, never the truth of the underlying claims; a passing record's event may still misdescribe what changed, and no execution authority follows from a pass. First run (2026-12-22): the worked example in `example/requalification-event/` conforms, including the cross-record rules.
