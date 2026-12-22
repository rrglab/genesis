#!/usr/bin/env python3
"""Tests for tools/validate_genesis_profiles.py.

Runs the validator as a subprocess against the two worked example records
and against mutated copies that must fail, each with its named rule. The
mutations are generated at runtime from the examples into a temporary
directory; no fixture files are kept.

One expected outcome is a failure, and it is a finding, not a test defect:
the compliance evidence bundle worked example does not name its framework
edition in provenance, which its own profile requires (section 4, rule
B14 here). The suite asserts exactly that single violation for the bundle
example so the finding stays visible until the example record is
re-issued. Every other rule the bundle example is subject to passes.

Usage: python3 tools/test_validate_genesis_profiles.py
Exit code 0 = all expectations met, 1 = an expectation failed.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "tools" / "validate_genesis_profiles.py"
BUNDLE_EXAMPLE = ROOT / "example" / "compliance-evidence" / "genesis-compliance-evidence.json"
EVENT_EXAMPLE = ROOT / "example" / "requalification-event" / "genesis-requalification-event.json"

FAILURES: list[str] = []


def run_validator(record_path: Path, bundle_path: Path | None = None) -> tuple[int, str]:
    cmd = [sys.executable, str(VALIDATOR), str(record_path)]
    if bundle_path is not None:
        cmd += ["--bundle", str(bundle_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode, proc.stdout + proc.stderr


def expect(name: str, condition: bool, detail: str = "") -> None:
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" -- {detail}" if detail and not condition else ""))
    if not condition:
        FAILURES.append(name)


def mutated(source: Path, fn, tmp: Path, name: str) -> Path:
    record = json.loads(source.read_text(encoding="utf-8"))
    fn(record)
    out = tmp / name
    out.write_text(json.dumps(record, indent=1, ensure_ascii=False), encoding="utf-8")
    return out


def main() -> int:
    bundle = json.loads(BUNDLE_EXAMPLE.read_text(encoding="utf-8"))
    event = json.loads(EVENT_EXAMPLE.read_text(encoding="utf-8"))

    # --- Positive expectations -------------------------------------------
    code, out = run_validator(EVENT_EXAMPLE)
    expect("event example conforms", code == 0, out)

    code, out = run_validator(EVENT_EXAMPLE, BUNDLE_EXAMPLE)
    expect("event example conforms with bundle cross-checks", code == 0, out)

    code, out = run_validator(BUNDLE_EXAMPLE)
    expect(
        "bundle example fails only on B14 (known finding)",
        code == 1 and out.count("VIOLATION") == 1 and "B14" in out,
        out,
    )

    # A bundle with the provenance gap repaired conforms in full. (The
    # mutation breaks the record's core digests; that is the core
    # checker's concern, not the profile validator's, and is why repairing
    # the shipped example means re-issuing the record, not editing it.)
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)

        def fix_provenance(record):
            record["provenance"]["contributors"].append(
                {
                    "kind": "external_source",
                    "name": "Example Instrument, 2026 edition (example-framework/2026)",
                    "role": "framework edition text",
                    "contribution": "The edition the assessment is against.",
                    "assertion_class": "gathered_log",
                }
            )

        fixed = mutated(BUNDLE_EXAMPLE, fix_provenance, tmp, "bundle-fixed.json")
        code, out = run_validator(fixed)
        expect("bundle with provenance repaired conforms", code == 0, out)

        # --- Bundle negative cases (each must fail, naming its rule) -----
        bundle_cases = [
            (
                "NB1 state outside the closed enum",
                lambda r: r["compliance_evidence_bundle"]["assessment"].__setitem__("state", "COMPLIANT"),
                "B10",
            ),
            (
                "NB2 evidence reference without a target digest",
                lambda r: r["compliance_evidence_bundle"]["evidence_refs"][0].pop("target_digest"),
                "B6",
            ),
            (
                "NB3 verification result names an unbound digest",
                lambda r: r["compliance_evidence_bundle"]["verification_result"].__setitem__(
                    "checked_target_digest", "sha256:" + "0" * 64
                ),
                "B8",
            ),
            (
                "NB4 non-conclusion rule replaced by a conformity claim",
                lambda r: r["compliance_evidence_bundle"]["assessment"].__setitem__(
                    "non_conclusion_rule", "This assessment is a legal conformity conclusion."
                ),
                "B11",
            ),
            (
                "NB5 empty provision_refs",
                lambda r: r["compliance_evidence_bundle"].__setitem__("provision_refs", []),
                "B3",
            ),
            (
                "NB6 value.not_produced omits the non-conclusions",
                lambda r: r["value"].__setitem__("not_produced", ["No independent verification."]),
                "B13",
            ),
        ]
        for name, fn, rule in bundle_cases:
            path = mutated(BUNDLE_EXAMPLE, fn, tmp, name.split()[0] + ".json")
            code, out = run_validator(path)
            expect(name, code == 1 and rule in out, out)

        # --- Event negative cases ---------------------------------------
        event_cases = [
            (
                "NE1 digest trigger with equal digests",
                lambda r: r["requalification_event"]["trigger"].__setitem__(
                    "old_target_digest", r["requalification_event"]["trigger"]["new_target_digest"]
                ),
                "E3",
            ),
            (
                "NE2 edition trigger without a change record digest",
                lambda r: (
                    r["requalification_event"]["trigger"].__setitem__("type", "registered_edition_change"),
                    r["requalification_event"]["trigger"].__setitem__("change_record_digest", None),
                    r["requalification_event"]["trigger"].__setitem__("old_target_digest", None),
                    r["requalification_event"]["trigger"].__setitem__("new_target_digest", None),
                ),
                "E3",
            ),
            (
                "NE3 invalidation outcome other than UNASSESSED",
                lambda r: r["requalification_event"]["invalidation"].__setitem__(
                    "assessment_state_after", "PARTIALLY_SUPPORTED"
                ),
                "E5",
            ),
            (
                "NE4 re-qualification task not OPEN at creation",
                lambda r: r["requalification_event"]["requalification_task"].__setitem__("status", "CLOSED"),
                "E6",
            ),
            (
                "NE5 artifact not bound to the new target digest",
                lambda r: r["artifact"]["files"][0].__setitem__(
                    "sha256", r["requalification_event"]["trigger"]["old_target_digest"].removeprefix("sha256:")
                ),
                "E8",
            ),
            (
                "NE6 non-authority rule inverted",
                lambda r: r["requalification_event"].__setitem__(
                    "non_authority_rule", "This event grants execution authority."
                ),
                "E7",
            ),
        ]
        for name, fn, rule in event_cases:
            path = mutated(EVENT_EXAMPLE, fn, tmp, name.split()[0] + ".json")
            code, out = run_validator(path)
            expect(name, code == 1 and rule in out, out)

        # --- Cross-record negative case ---------------------------------
        def wrong_control(record):
            record["requalification_event"]["affected"]["controls"] = ["CTRL-OTHER"]

        path = mutated(EVENT_EXAMPLE, wrong_control, tmp, "NX1.json")
        code, out = run_validator(path, BUNDLE_EXAMPLE)
        expect("NX1 affected controls omit the bundle's control", code == 1 and "X1" in out, out)

    print()
    if FAILURES:
        print(f"{len(FAILURES)} expectation(s) failed: {', '.join(FAILURES)}")
        return 1
    print("all expectations met")
    return 0


if __name__ == "__main__":
    sys.exit(main())
