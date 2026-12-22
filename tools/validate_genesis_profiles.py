#!/usr/bin/env python3
"""Profile-specific validation for the two REG-02 Genesis profiles.

Companion to tools/verify_genesis.py. The core checker verifies that a
genesis-record/0.2 record is internally consistent: structure, digests and
chain. It does not check that a record carrying a profile payload actually
conforms to that profile. This tool does exactly that, for the two profiles
defined in spec/PROFILE-COMPLIANCE-EVIDENCE-BUNDLE-v0.md and
spec/PROFILE-REQUALIFICATION-EVENT-v0.md: required fields with the meanings
the profiles declare, the closed enums, and the cross-field rules the
profiles themselves state (digest binding between verification result,
evidence references and the record's artifact; trigger-type digest rules;
the fixed invalidation outcome; the task-at-creation state).

HONESTY BOUND (normative for this tool): profile validation checks
conformance to the profile, never the truth of the underlying claims. A
record that passes this tool conforms to its profile's declared semantics;
its assessment may still be wrong, its evidence may still be misleading,
and no legal conformity conclusion follows from a pass. A pass is a
statement about the record's shape and internal bindings, nothing more.
This is the same bound the core checker states for itself, applied one
layer up.

Usage:
    python3 tools/validate_genesis_profiles.py <record.json>
    python3 tools/validate_genesis_profiles.py <event.json> --bundle <bundle.json>

Exit codes: 0 = conforms, 1 = profile violations found, 2 = usage or
input error (unreadable record, no known profile payload).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
BARE_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")

BUNDLE_PROFILE = "genesis-compliance-evidence-bundle/0.1"
EVENT_PROFILE = "genesis-requalification-event/0.1"
CORE_PROFILE = "genesis-record/0.2"

ASSESSMENT_STATES = {
    "SUPPORTED_BY_EVIDENCE",
    "PARTIALLY_SUPPORTED",
    "GAP",
    "NOT_APPLICABLE",
    "UNAVAILABLE",
    "UNASSESSED",
}

TRIGGER_TYPES = {"registered_edition_change", "controlled_system_target_digest_change"}


class Violations:
    def __init__(self) -> None:
        self.items: list[str] = []

    def add(self, rule: str, message: str) -> None:
        self.items.append(f"{rule}: {message}")

    def __bool__(self) -> bool:
        return bool(self.items)


def _nonempty(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _require(v: Violations, rule: str, obj, field: str, where: str) -> None:
    if not isinstance(obj, dict) or not _nonempty(obj.get(field)):
        v.add(rule, f"{where}.{field} is required and must be a non-empty string")


def _principal_digest(record) -> str | None:
    try:
        sha = record["artifact"]["files"][0]["sha256"]
    except (KeyError, IndexError, TypeError):
        return None
    return sha if isinstance(sha, str) and BARE_DIGEST_RE.match(sha) else None


def _not_produced_text(record) -> str:
    value = record.get("value", {})
    items = value.get("not_produced", []) if isinstance(value, dict) else []
    return " | ".join(str(i) for i in items).lower()


# ---------------------------------------------------------------------------
# Compliance evidence bundle profile
# ---------------------------------------------------------------------------

def validate_bundle(record) -> Violations:
    v = Violations()
    p = record.get("compliance_evidence_bundle")
    if not isinstance(p, dict):
        v.add("B1", "record carries no compliance_evidence_bundle payload object")
        return v

    if p.get("profile") != BUNDLE_PROFILE:
        v.add("B1", f"payload.profile must be {BUNDLE_PROFILE!r}")
    if p.get("profile_of") != CORE_PROFILE:
        v.add("B1", f"payload.profile_of must be {CORE_PROFILE!r}")

    framework = p.get("framework", {})
    for field in ("name", "instrument", "edition", "edition_ref"):
        _require(v, "B2", framework, field, "framework")

    provision_refs = p.get("provision_refs")
    if not isinstance(provision_refs, list) or not provision_refs:
        v.add("B3", "provision_refs is required and must be a non-empty list")
        provision_refs = []
    for i, ref in enumerate(provision_refs):
        _require(v, "B3", ref, "provision", f"provision_refs[{i}]")
        _require(v, "B3", ref, "title", f"provision_refs[{i}]")

    control = p.get("control", {})
    for field in ("control_id", "statement", "owner_role"):
        _require(v, "B4", control, field, "control")

    requirement = p.get("evidence_requirement", {})
    for field in ("requirement_id", "statement", "required_evidence_class"):
        _require(v, "B5", requirement, field, "evidence_requirement")

    evidence_refs = p.get("evidence_refs")
    if not isinstance(evidence_refs, list) or not evidence_refs:
        v.add("B6", "evidence_refs is required and must be a non-empty list")
        evidence_refs = []
    for i, ref in enumerate(evidence_refs):
        if not isinstance(ref, dict):
            v.add("B6", f"evidence_refs[{i}] must be an object")
            continue
        _require(v, "B6", ref, "locator", f"evidence_refs[{i}]")
        _require(v, "B6", ref, "immutability", f"evidence_refs[{i}]")
        for field in ("target_digest", "about_digest"):
            digest = ref.get(field)
            if not (isinstance(digest, str) and DIGEST_RE.match(digest)):
                v.add(
                    "B6",
                    f"evidence_refs[{i}].{field} must be a sha256: digest; "
                    "a locator without a target digest is not an evidence reference in this profile",
                )

    result = p.get("verification_result", {})
    for field in ("method", "result", "independence"):
        _require(v, "B7", result, field, "verification_result")
    checked = result.get("checked_target_digest")
    if not (isinstance(checked, str) and DIGEST_RE.match(checked)):
        v.add("B7", "verification_result.checked_target_digest must be a sha256: digest")
        checked = None

    principal = _principal_digest(record)
    target_digests = {
        ref.get("target_digest") for ref in evidence_refs if isinstance(ref, dict)
    }
    about_digests = {
        ref.get("about_digest") for ref in evidence_refs if isinstance(ref, dict)
    }
    bound_digests = set(target_digests) | set(about_digests)
    if principal:
        bound_digests.add("sha256:" + principal)

    if checked is not None and checked not in bound_digests:
        v.add(
            "B8",
            "verification_result.checked_target_digest names a digest that is neither "
            "the artifact principal digest nor any evidence reference digest; "
            "a result that does not name the digest it checked binds to nothing",
        )

    assessment = p.get("assessment", {})
    state = assessment.get("state")
    if state not in ASSESSMENT_STATES:
        v.add(
            "B10",
            f"assessment.state {state!r} is not one of the six profile states; "
            "this profile has no COMPLIANT, CONFORMING, APPROVED or AUTHORISED state",
        )
    if state == "SUPPORTED_BY_EVIDENCE" and checked is not None:
        if checked not in target_digests:
            v.add(
                "B9",
                "state SUPPORTED_BY_EVIDENCE requires the verification result to name "
                "the same target digest as a bound evidence reference",
            )
        if principal and ("sha256:" + principal) not in about_digests:
            v.add(
                "B9",
                "state SUPPORTED_BY_EVIDENCE requires at least one evidence reference "
                "whose about_digest is the artifact principal digest",
            )
    for field in ("assessed_at", "assessor", "basis"):
        _require(v, "B11", assessment, field, "assessment")
    rule_text = assessment.get("non_conclusion_rule")
    if not _nonempty(rule_text):
        v.add("B11", "assessment.non_conclusion_rule is required")
    else:
        lowered = rule_text.lower()
        if "not a legal conformity conclusion" not in lowered:
            v.add("B11", "assessment.non_conclusion_rule must state that the state is not a legal conformity conclusion")
        if "no execution authority" not in lowered:
            v.add("B11", "assessment.non_conclusion_rule must state that the state grants no execution authority")

    validity = p.get("validity", {})
    for field in ("valid_from", "valid_until", "review_date", "review_trigger"):
        _require(v, "B12", validity, field, "validity")
    valid_from, valid_until = validity.get("valid_from"), validity.get("valid_until")
    if _nonempty(valid_from) and _nonempty(valid_until) and str(valid_from) > str(valid_until):
        v.add("B12", "validity.valid_from must not be after validity.valid_until")

    not_produced = _not_produced_text(record)
    if "no legal conformity conclusion" not in not_produced:
        v.add("B13", "value.not_produced must include, in substance, no legal conformity conclusion (profile section 4)")
    if "no execution authority" not in not_produced:
        v.add("B13", "value.not_produced must include, in substance, no execution authority (profile section 4)")

    provenance_text = json.dumps(record.get("provenance", {}), ensure_ascii=False)
    edition_ref = framework.get("edition_ref")
    instrument_name = framework.get("instrument")
    if not (
        (_nonempty(edition_ref) and edition_ref in provenance_text)
        or (_nonempty(instrument_name) and instrument_name in provenance_text)
    ):
        v.add(
            "B14",
            "provenance does not name the framework edition as an external source; "
            "profile section 4 requires the edition named in the payload to appear in provenance",
        )

    return v


# ---------------------------------------------------------------------------
# Re-qualification event profile
# ---------------------------------------------------------------------------

def validate_event(record, bundle_record=None) -> Violations:
    v = Violations()
    p = record.get("requalification_event")
    if not isinstance(p, dict):
        v.add("E1", "record carries no requalification_event payload object")
        return v

    if p.get("profile") != EVENT_PROFILE:
        v.add("E1", f"payload.profile must be {EVENT_PROFILE!r}")
    if p.get("profile_of") != CORE_PROFILE:
        v.add("E1", f"payload.profile_of must be {CORE_PROFILE!r}")

    trigger = p.get("trigger", {})
    trigger_type = trigger.get("type")
    if trigger_type not in TRIGGER_TYPES:
        v.add("E2", f"trigger.type {trigger_type!r} is not one of the two profile trigger types")
    _require(v, "E2", trigger, "detected_at", "trigger")

    change_digest = trigger.get("change_record_digest")
    old_digest = trigger.get("old_target_digest")
    new_digest = trigger.get("new_target_digest")
    if trigger_type == "registered_edition_change":
        if not (isinstance(change_digest, str) and DIGEST_RE.match(change_digest)):
            v.add("E3", "registered_edition_change requires trigger.change_record_digest as a sha256: digest")
        if old_digest is not None or new_digest is not None:
            v.add("E3", "registered_edition_change requires old_target_digest and new_target_digest to be null")
    elif trigger_type == "controlled_system_target_digest_change":
        for field, digest in (("old_target_digest", old_digest), ("new_target_digest", new_digest)):
            if not (isinstance(digest, str) and DIGEST_RE.match(digest)):
                v.add("E3", f"controlled_system_target_digest_change requires trigger.{field} as a sha256: digest")
        if (
            isinstance(old_digest, str)
            and isinstance(new_digest, str)
            and old_digest == new_digest
        ):
            v.add("E3", "old_target_digest and new_target_digest must differ; equal digests record no change and are not a trigger")
        _require(v, "E3", trigger, "target_ref", "trigger")
        if change_digest is not None:
            v.add("E3", "controlled_system_target_digest_change requires change_record_digest to be null")
        if not _nonempty(trigger.get("change_record_note")):
            v.add("E3", "controlled_system_target_digest_change requires change_record_note saying why change_record_digest is null")

    affected = p.get("affected", {})
    controls = affected.get("controls")
    assessments = affected.get("assessments")
    provision_refs = affected.get("provision_refs")
    if not isinstance(controls, list) or not controls:
        v.add("E4", "affected.controls is required and must be a non-empty list")
        controls = []
    if not isinstance(assessments, list) or not assessments:
        v.add("E4", "affected.assessments is required and must be a non-empty list")
        assessments = []
    if not isinstance(provision_refs, list):
        v.add("E4", "affected.provision_refs is required and must be a list")
        provision_refs = []
    elif trigger_type == "registered_edition_change" and not provision_refs:
        v.add("E4", "registered_edition_change requires at least one affected.provision_refs entry")

    invalidation = p.get("invalidation", {})
    if invalidation.get("assessment_state_after") != "UNASSESSED":
        v.add("E5", "invalidation.assessment_state_after must be UNASSESSED; no other value is permitted in this profile")
    if invalidation.get("qualification_after") != "UNKNOWN":
        v.add("E5", "invalidation.qualification_after must be UNKNOWN; no other value is permitted in this profile")
    _require(v, "E5", invalidation, "effective_at", "invalidation")
    _require(v, "E5", invalidation, "rule", "invalidation")
    if (
        _nonempty(invalidation.get("effective_at"))
        and _nonempty(trigger.get("detected_at"))
        and invalidation["effective_at"] != trigger["detected_at"]
        and not _nonempty(invalidation.get("effective_at_note"))
    ):
        v.add(
            "E5",
            "invalidation.effective_at differs from trigger.detected_at without an "
            "invalidation.effective_at_note saying why",
        )

    task = p.get("requalification_task", {})
    for field in ("task_id", "title", "created_at", "completion_rule"):
        _require(v, "E6", task, field, "requalification_task")
    if task.get("status") != "OPEN":
        v.add("E6", "requalification_task.status must be OPEN at creation")
    completion_rule = task.get("completion_rule")
    if _nonempty(completion_rule) and "new" not in completion_rule.lower():
        v.add(
            "E6",
            "requalification_task.completion_rule must require new evidence bound to the "
            "new edition or the new target digest; re-using invalidated evidence is a profile violation",
        )

    rule_text = p.get("non_authority_rule")
    if not _nonempty(rule_text):
        v.add("E7", "non_authority_rule is required")
    else:
        lowered = rule_text.lower()
        if "no execution authority" not in lowered:
            v.add("E7", "non_authority_rule must state that the event grants no execution authority")
        if "no legal conformity conclusion" not in lowered:
            v.add("E7", "non_authority_rule must state that the event makes no legal conformity conclusion")

    if trigger_type == "controlled_system_target_digest_change" and isinstance(new_digest, str):
        principal = _principal_digest(record)
        if principal is not None and ("sha256:" + principal) != new_digest:
            v.add(
                "E8",
                "for a target digest trigger, artifact.files[0].sha256 must be the new "
                "target digest, so the core adoption binding and the payload cannot disagree",
            )

    not_produced = _not_produced_text(record)
    for needle, label in (
        ("no re-qualification", "no re-qualification (the task is OPEN)"),
        ("no legal conformity conclusion", "no legal conformity conclusion"),
        ("no execution authority", "no execution authority"),
    ):
        if needle not in not_produced:
            v.add("E9", f"value.not_produced must include, in substance: {label} (profile section 4)")

    if bundle_record is not None:
        bundle = bundle_record.get("compliance_evidence_bundle", {})
        bundle_control = bundle.get("control", {}).get("control_id")
        if bundle_control and bundle_control not in controls:
            v.add("X1", f"affected.controls does not include the affected bundle's control {bundle_control!r}")
        bundle_provisions = [
            ref.get("provision")
            for ref in bundle.get("provision_refs", [])
            if isinstance(ref, dict)
        ]
        for entry in provision_refs:
            text = str(entry)
            if not any(
                prov and (prov in text or text in prov) for prov in bundle_provisions
            ):
                v.add(
                    "X2",
                    f"affected.provision_refs entry {text!r} matches no provision referenced "
                    "by the affected bundle",
                )
        bundle_id = bundle_record.get("record_id")
        if bundle_id and not any(bundle_id in str(a) for a in assessments):
            v.add("X3", "affected.assessments does not reference the affected bundle's record_id")

    return v


def main(argv) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    record_path = Path(argv[1])
    bundle_path = None
    i = 2
    while i < len(argv):
        if argv[i] == "--bundle" and i + 1 < len(argv):
            bundle_path = Path(argv[i + 1])
            i += 2
        else:
            print(f"unknown argument: {argv[i]}")
            return 2
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"cannot read record {record_path}: {exc}")
        return 2
    bundle_record = None
    if bundle_path is not None:
        try:
            bundle_record = json.loads(bundle_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"cannot read bundle {bundle_path}: {exc}")
            return 2

    if "compliance_evidence_bundle" in record:
        violations = validate_bundle(record)
        kind = "compliance evidence bundle profile"
    elif "requalification_event" in record:
        violations = validate_event(record, bundle_record)
        kind = "re-qualification event profile"
    else:
        print("record carries neither a compliance_evidence_bundle nor a requalification_event payload; nothing to validate")
        return 2

    if violations:
        print(f"PROFILE VALIDATION FAILED ({kind}): {record_path}")
        for item in violations.items:
            print(f"  VIOLATION {item}")
        print(
            "Note: a failure means the record does not conform to its profile's declared "
            "semantics. It is not a finding about the truth of any claim in the record."
        )
        return 1
    print(f"profile conformance: OK ({kind}): {record_path}")
    print(
        "Note: conformance to the profile only. This does not verify the truth of any "
        "claim, the correctness of any assessment, or legal conformity."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
