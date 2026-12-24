#!/usr/bin/env python3
"""Tests for the adoption-signature check in tools/verify_genesis.py.

The SIGNED branch of the canonical checker dispatches on the adoption
signature object's method (SPEC-KODE-v0.md sections 3.8/3.9):

  * the shipped email-adopted example passes with stdout byte-identical
    to example/checker-output.txt (the historical record is preserved,
    and its evidence form is validated structurally, as before);
  * a non-empty placeholder in place of the signature object — the
    exact mutation the 2026-12-23 Ed25519 review (Index 3833bd9d)
    showed passing with byte-identical output — now fails, naming
    signature authenticity NOT VERIFIED;
  * an ed25519 signature object is verified cryptographically against
    the public key bound in the record itself, over the adoption
    signing bytes (the REHT-GENESIS-ADOPTION-V1 domain prefix and the
    canonical encoding of the record id, the three digests the
    adoption binds, the adoption statement, the identity binding, the
    adoption time and the key id — the WC #246 binding); a flipped
    signature value fails, a missing public key fails closed as NOT
    VERIFIED, and changing only the identity binding or only the
    adoption statement after signing fails verification, because both
    are inside the signed bytes; the pass note names the evidence
    level (a self-asserted key, not an externally pinned identity);
  * an unknown method fails closed;
  * the two UNSIGNED_DRAFT examples are untouched by the dispatch.

The ed25519 fixtures are generated at runtime with a synthetic key;
no fixture files are kept and no real key is used anywhere. Generating
them needs the `cryptography` library in the Python running this
suite. The checker itself stays stdlib-only and imports the library
lazily, only in the ed25519 branch; when a cryptography-free
interpreter is available, the suite also exercises that fail-closed
path (the signature is reported NOT VERIFIED, never passed).

Usage: python3 tools/test_verify_genesis_signature.py
Exit code 0 = all expectations met, 1 = an expectation failed.
"""

from __future__ import annotations

import base64
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "tools" / "verify_genesis.py"
EXAMPLE_DIR = ROOT / "example"
SIGNED_EXAMPLE = EXAMPLE_DIR / "genesis-provider-declared.json"
SIGNED_ARTIFACT = EXAMPLE_DIR / "artifact" / "src" / "traxin" / "compute_exchange.py"
SIGNED_INTOTO = EXAMPLE_DIR / "genesis-provider-declared.intoto.json"
SIGNED_DEFENCE = EXAMPLE_DIR / "genesis-provider-declared.defence.json"
SIGNED_VIEW = EXAMPLE_DIR / "genesis-provider-declared.adoption-view.md"
CHECKER_OUTPUT = EXAMPLE_DIR / "checker-output.txt"
BUNDLE_EXAMPLE = EXAMPLE_DIR / "compliance-evidence" / "genesis-compliance-evidence.json"
BUNDLE_VIEW = EXAMPLE_DIR / "compliance-evidence" / "genesis-compliance-evidence.adoption-view.md"
EVENT_EXAMPLE = EXAMPLE_DIR / "requalification-event" / "genesis-requalification-event.json"
EVENT_VIEW = EXAMPLE_DIR / "requalification-event" / "genesis-requalification-event.adoption-view.md"

FAILURES: list[str] = []


def canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def run_checker(record_path: Path, *extra: str,
                interpreter: str | None = None) -> tuple[int, str, str]:
    cmd = [interpreter or sys.executable, str(CHECKER), str(record_path),
           *extra]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def expect(name: str, condition: bool, detail: str = "") -> None:
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" -- {detail}" if detail and not condition else ""))
    if not condition:
        FAILURES.append(name)


def mutated(fn, tmp: Path, name: str) -> Path:
    record = json.loads(SIGNED_EXAMPLE.read_text(encoding="utf-8"))
    fn(record)
    out = tmp / name
    out.write_text(json.dumps(record, indent=1, ensure_ascii=False),
                   encoding="utf-8")
    return out


def expected_example_stdout() -> str:
    lines = CHECKER_OUTPUT.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines)
                 if line.startswith("record: "))
    end = next(i for i, line in enumerate(lines)
               if line.startswith("NOT PROVEN by any genesis record"))
    return "\n".join(lines[start:end + 1]) + "\n"


def main() -> int:
    # --- The historical email-adopted example is preserved --------------
    code, stdout, stderr = run_checker(
        SIGNED_EXAMPLE,
        "--artifact", str(SIGNED_ARTIFACT),
        "--intoto", str(SIGNED_INTOTO),
        "--defence", str(SIGNED_DEFENCE),
        "--adoption-view", str(SIGNED_VIEW))
    expect("email-adopted example passes", code == 0, stdout + stderr)
    expect("email-adopted example stdout unchanged",
           stdout == expected_example_stdout(),
           "stdout differs from example/checker-output.txt")

    # --- The UNSIGNED_DRAFT examples are untouched ----------------------
    for label, example, view in [
            ("compliance-evidence bundle", BUNDLE_EXAMPLE, BUNDLE_VIEW),
            ("requalification event", EVENT_EXAMPLE, EVENT_VIEW)]:
        code, stdout, stderr = run_checker(
            example, "--adoption-view", str(view))
        expect(f"UNSIGNED_DRAFT example passes: {label}", code == 0,
               stdout + stderr)

    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import \
            Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import \
            Encoding, PublicFormat
    except ImportError:
        expect("cryptography available to generate ed25519 fixtures",
               False, "run this suite with a Python that has the "
                      "`cryptography` library installed")
        return finish()

    key = Ed25519PrivateKey.generate()
    pub_raw = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    key_id = "synthetic-test-key-1"

    def ed25519_object(record) -> dict:
        adoption = record["signature"]["adoption"]
        payload = b"REHT-GENESIS-ADOPTION-V1\x00" + canon({
            "record_id": record["record_id"],
            "record_digest": record["signature"]["record_digest"],
            "view_digest": adoption["view_digest"],
            "artifact_digest": adoption["artifact_digest"],
            "statement": adoption["statement"],
            "identity_binding": adoption["identity_binding"],
            "adopted_at": adoption["adopted_at"],
            "key_id": key_id,
        })
        return {
            "method": "ed25519",
            "key_id": key_id,
            "public_key": base64.b64encode(pub_raw).decode("ascii"),
            "value": base64.b64encode(key.sign(payload)).decode("ascii"),
        }

    def signed_record() -> dict:
        record = json.loads(SIGNED_EXAMPLE.read_text(encoding="utf-8"))
        record["signature"]["adoption"]["signature"] = \
            ed25519_object(record)
        return record

    def write_record(record, tmp: Path, name: str) -> Path:
        out = tmp / name
        out.write_text(json.dumps(record, indent=1, ensure_ascii=False),
                       encoding="utf-8")
        return out

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)

        # A preserved draft-to-signed transition can change record/view
        # digests, but never the adopted artifact. Arbitrary hexadecimal
        # strings are evidence claims, not independently checked bindings.
        path = mutated(lambda r: r["signature"]["adoption"]["signature"].__setitem__(
            "adopted_artifact_digest", "0" * 64), tmp, "email-wrong-artifact.json")
        code, stdout, stderr = run_checker(path)
        expect("email evidence referring to another artifact fails",
               code == 1 and "artifact digest mismatch" in stdout + stderr, stdout + stderr)
        path = mutated(lambda r: r["signature"]["adoption"]["signature"].__setitem__(
            "adopted_record_digest", "not-a-sha256"), tmp, "email-invalid-digest.json")
        code, stdout, stderr = run_checker(path)
        expect("email evidence malformed adopted digest fails",
               code == 1 and "invalid SHA-256" in stdout + stderr, stdout + stderr)

        # --- The review's placeholder mutation now fails ----------------
        path = mutated(
            lambda r: r["signature"]["adoption"].__setitem__(
                "signature", "unverified-placeholder"),
            tmp, "placeholder.json")
        code, stdout, stderr = run_checker(path)
        out = stdout + stderr
        expect("placeholder signature fails", code == 1, out)
        expect("placeholder failure names NOT VERIFIED",
               "signature authenticity NOT VERIFIED" in out, out)

        # --- Email evidence with a missing element fails ----------------
        path = mutated(
            lambda r: r["signature"]["adoption"]["signature"]
            ["evidence"].pop("message_id"),
            tmp, "email-incomplete.json")
        code, stdout, stderr = run_checker(path)
        out = stdout + stderr
        expect("email evidence without message_id fails",
               code == 1 and "evidence.message_id" in out, out)

        # --- A genuinely signed ed25519 adoption passes -----------------
        signed_path = mutated(
            lambda r: r["signature"]["adoption"].__setitem__(
                "signature", ed25519_object(r)),
            tmp, "ed25519-signed.json")
        code, stdout, stderr = run_checker(signed_path)
        out = stdout + stderr
        expect("ed25519-signed adoption passes", code == 0, out)
        expect("ed25519 pass names the verification",
               "Ed25519 signature verified against the public key bound "
               "in the record" in out, out)
        expect("ed25519 pass names the self-asserted evidence level",
               "self-asserted key" in out
               and "not an externally pinned identity" in out, out)

        # --- Changed identity binding breaks the signature --------------
        record = signed_record()
        record["signature"]["adoption"]["identity_binding"]["ref"] = \
            "mallory@evil.example"
        path = write_record(record, tmp, "ed25519-identity-changed.json")
        code, stdout, stderr = run_checker(path)
        out = stdout + stderr
        expect("ed25519 with changed identity_binding fails",
               code == 1 and "does not verify" in out, out)

        # --- Changed adoption statement breaks the signature ------------
        record = signed_record()
        record["signature"]["adoption"]["statement"] += \
            " (altered after signing)"
        path = write_record(record, tmp, "ed25519-statement-changed.json")
        code, stdout, stderr = run_checker(path)
        out = stdout + stderr
        expect("ed25519 with changed statement fails",
               code == 1 and "does not verify" in out, out)

        # --- One flipped value in the signature fails -------------------
        def flip_value(record):
            obj = ed25519_object(record)
            value = obj["value"]
            replacement = "A" if value[12] != "A" else "B"
            obj["value"] = value[:12] + replacement + value[13:]
            record["signature"]["adoption"]["signature"] = obj

        path = mutated(flip_value, tmp, "ed25519-flipped.json")
        code, stdout, stderr = run_checker(path)
        out = stdout + stderr
        expect("flipped ed25519 signature fails",
               code == 1 and "does not verify" in out, out)

        # --- ed25519 without a public key fails closed ------------------
        def drop_key(record):
            obj = ed25519_object(record)
            del obj["public_key"]
            record["signature"]["adoption"]["signature"] = obj

        path = mutated(drop_key, tmp, "ed25519-no-key.json")
        code, stdout, stderr = run_checker(path)
        out = stdout + stderr
        expect("ed25519 without public_key fails as NOT VERIFIED",
               code == 1 and "NOT VERIFIED" in out, out)

        # --- An unknown method fails closed ------------------------------
        path = mutated(
            lambda r: r["signature"]["adoption"].__setitem__(
                "signature", {"method": "carrier-pigeon",
                              "note": "trust me"}),
            tmp, "unknown-method.json")
        code, stdout, stderr = run_checker(path)
        out = stdout + stderr
        expect("unknown signature method fails as NOT VERIFIED",
               code == 1 and "unknown method" in out
               and "NOT VERIFIED" in out, out)

        # --- Without the library, ed25519 fails closed ------------------
        bare = None
        for candidate in ["/usr/bin/python3", sys.executable]:
            probe = subprocess.run(
                [candidate, "-c", "import cryptography"],
                capture_output=True)
            if probe.returncode != 0:
                bare = candidate
                break
        if bare is not None:
            code, stdout, stderr = run_checker(signed_path,
                                               interpreter=bare)
            out = stdout + stderr
            expect("ed25519 without cryptography library fails closed",
                   code == 1 and "not available" in out
                   and "NOT VERIFIED" in out, out)
        else:
            print("[NOTE] no cryptography-free interpreter found; "
                  "library-missing case not run")

    return finish()


def finish() -> int:
    print()
    if FAILURES:
        print(f"{len(FAILURES)} expectation(s) failed: "
              f"{', '.join(FAILURES)}")
        return 1
    print("all expectations met")
    return 0


if __name__ == "__main__":
    sys.exit(main())
