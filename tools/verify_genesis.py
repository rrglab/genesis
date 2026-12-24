#!/usr/bin/env python3
"""verify_genesis.py — stdlib checker for Genesis records (genesis-record/0.2, code profile).

Validates a record against SPEC-KODE-v0.md (genesis-record/0.2):
  * required-field completeness for the canonical top-level fields
    (mandate, artifact, genesis_trace, verification, effect, provenance,
     value, signature — plus envelope, limitations, observation_coverage,
     highlights, challenge, defence_ref)
  * canonicalisation + digest recomputation: mandate digest, record digest,
    every steering-event hash, trace root, event count
  * the 0.2 artifact_delta rule: every decisive/substantial event carries
    either a structured artifact_delta (before state -> causal delta ->
    after state) or an explicit no_artifact_effect marker with a reason —
    never both, never neither
  * highlights recomputed by the locked rule (rule-chosen, not sender-chosen)
  * three separate assurance dimensions: trace_assurance (G0-G4) and
    artifact_verification (V0-V4) in the record; defence only in the
    separate appended defence object — a defence key inside assurance is
    a spec violation
  * adoption view binding: signature.adoption.view_digest, checked against
    the rendered view with --adoption-view
  * artifact digest (SHA-256) and git blob SHA-1 recomputation, with --artifact
  * commit existence, with --repo (a local clone; uses `git cat-file`)
  * limitation line present verbatim, both languages, in the variant that
    matches the record's signature status (SPEC §3.9): the DRAFT variant is
    required while status is UNSIGNED_DRAFT; the SIGNED variant is permitted
    only on a SIGNED record — a signed-variant line on an unsigned record
    is a semantic leak and fails
  * signature / adoption status and digest equality
  * adoption signature authenticity, dispatched on the signature object's
    method (SPEC §3.8/§3.9): an unstructured signature object, an unknown
    method, or a signature that cannot be checked is reported as
    "signature authenticity NOT VERIFIED" — a receiver must treat such a
    record as unsigned; the "email" method is validated as structural
    evidence (account-bound, not cryptographic); the "ed25519" method is
    verified cryptographically against the public key bound in the record
    itself — a self-asserted key (the D2 evidence level, not an
    externally pinned identity) — over the adoption signing bytes: the
    REHT-GENESIS-ADOPTION-V1 domain prefix and the canonical encoding of
    the record id, the three digests the adoption binds, the adoption
    statement, the identity binding, the adoption time and the key id
    (the binding the WC adoption gate uses, WC #246), when the
    `cryptography` library is available — and fails closed as NOT
    VERIFIED when it is not

Exit code 0 means "internally consistent and complete per spec" — NOT "true".
The checker verifies a representation's integrity, exactly as the limitation
line in every record states.

Usage:
  python3 verify_genesis.py RECORD.json [--artifact FILE] [--repo CLONE_DIR]
                                        [--intoto STATEMENT.json]
                                        [--defence DEFENCE.json]
                                        [--adoption-view VIEW.md]

With --intoto, the in-toto-style expression of the record is also validated:
_type, predicateType (the Genesis predicate), predicate identity, and that the
wrapper's subject digest matches the artifact digest in the Genesis payload.
With --defence, the appended defence object is validated against the record
(record_id, record_digest, status enum). With --adoption-view, the rendered
adoption view's SHA-256 is compared with signature.adoption.view_digest.
"""
import base64
import hashlib
import json
import subprocess
import sys

LIMIT_EN_SIGNED = "This record verifies the integrity of a disclosed steering trace and a signed adoption of the identified artifact. It does not by itself verify depth of thought, factual correctness, or comprehension. Comprehension may be tested through the linked defence process."
LIMIT_NO_SIGNED = "Denne posten verifiserer integriteten til et fremlagt styringsspor og en signert adopsjon av det identifiserte artefaktet. Den verifiserer ikke alene tankedybde, faktisk korrekthet eller forståelse. Forståelse kan prøves gjennom den tilknyttede forsvarsprosessen."
LIMIT_EN_DRAFT = "This record verifies the integrity of a disclosed steering trace of the identified artifact. The record is an unsigned draft: no adoption of the artifact has taken place, and none is claimed. It does not by itself verify depth of thought, factual correctness, or comprehension. Comprehension may be tested through the linked defence process."
LIMIT_NO_DRAFT = "Denne posten verifiserer integriteten til et fremlagt styringsspor for det identifiserte artefaktet. Posten er et usignert utkast: ingen adopsjon av artefaktet har funnet sted, og ingen adopsjon påstås. Den verifiserer ikke alene tankedybde, faktisk korrekthet eller forståelse. Forståelse kan prøves gjennom den tilknyttede forsvarsprosessen."

CANONICAL_FIELDS = ["mandate", "artifact", "genesis_trace", "verification",
                    "effect", "provenance", "value", "signature"]
ENVELOPE_FIELDS = ["record_version", "profile", "record_id", "created_at",
                   "limitations", "assurance", "observation_coverage",
                   "highlights", "challenge", "defence_ref"]
WEIGHT_RANK = {"decisive": 3, "substantial": 2, "minor": 1}
DELTA_BASES = ["git_history", "contemporaneous_documents", "documentary_record"]
DEFENCE_STATUSES = ["NOT_REQUESTED", "AVAILABLE", "PASSED", "FAILED"]
IDENTITY_TYPES = ["github", "domain", "institution", "self_signed"]


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def sha256_hex(b):
    return hashlib.sha256(b).hexdigest()


def git_blob_sha1(b):
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()


def require(obj, path, problems):
    cur = obj
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur or cur[part] is None:
            problems.append(f"missing required field: {path}")
            return None
        cur = cur[part]
    return cur


NOT_VERIFIED_CLAUSE = ("signature authenticity NOT VERIFIED, treat as "
                       "unsigned per SPEC 3.9")


ADOPTION_DOMAIN = b"REHT-GENESIS-ADOPTION-V1\x00"


def adoption_signing_bytes(record):
    """The exact bytes an ed25519 adoption signature binds (SPEC §3.8):
    the domain prefix REHT-GENESIS-ADOPTION-V1 and the canonical
    encoding of the adoption claim — the record id, the record digest,
    the view digest, the artifact digest, the adoption statement itself,
    the identity binding, the adoption time and the key id. This is the
    binding the World Commander adoption gate uses (WC #246,
    adoption_signing_bytes): the statement and the identity binding are
    inside the signed bytes, so changing either without re-signing
    fails verification. The key_id names the public key bound in the
    signature object itself."""
    adoption = record.get("signature", {}).get("adoption", {})
    sig_obj = adoption.get("signature")
    key_id = sig_obj.get("key_id") if isinstance(sig_obj, dict) else None
    return ADOPTION_DOMAIN + canon({
        "record_id": record.get("record_id"),
        "record_digest": record.get("signature", {}).get("record_digest"),
        "view_digest": adoption.get("view_digest"),
        "artifact_digest": adoption.get("artifact_digest"),
        "statement": adoption.get("statement"),
        "identity_binding": adoption.get("identity_binding"),
        "adopted_at": adoption.get("adopted_at"),
        "key_id": key_id,
    })


def check_adoption_signature(record, problems, notes):
    """Method dispatch for a SIGNED record's adoption signature.

    The SIGNED status claims an adoption happened and is bound by the
    signature object. What this checker can establish depends on the
    object's method:

      * not a structured object, or no method: nothing is established.
        The authenticity is NOT VERIFIED and a receiver must treat the
        record as unsigned (SPEC §3.9). A non-empty placeholder string
        lands here — presence is not verification;
      * "email": the evidence object is validated structurally (sender,
        message id and body digest, plus the three adopted digests the
        object carries). Account-bound evidence, not a cryptographic
        signature; completeness is all the checker claims;
      * "ed25519": the signature is verified cryptographically against
        the public key bound in the signature object itself, over
        adoption_signing_bytes() — the record id, the three digests,
        the adoption statement, the identity binding, the adoption
        time and the key id, under the REHT-GENESIS-ADOPTION-V1
        domain prefix. The key travels in the record: this is the
        self-asserted key of decision D2, a different and weaker
        evidence level than a key held in an externally pinned trust
        map with the identity pinned to it (the WC #246 route); this
        checker never reports the self-asserted level as pinned. The
        `cryptography` library is imported lazily, only in this
        branch; if it is unavailable the check fails closed as NOT
        VERIFIED — never as a pass;
      * any other method is unknown to this checker: NOT VERIFIED.
    """
    adoption = record.get("signature", {}).get("adoption", {})
    sig_obj = adoption.get("signature")
    if not isinstance(sig_obj, dict) or \
            not isinstance(sig_obj.get("method"), str):
        problems.append("status SIGNED but adoption.signature is not a "
                        "structured signature object with a method: "
                        + NOT_VERIFIED_CLAUSE)
        return
    method = sig_obj["method"]
    if method == "email":
        evidence = sig_obj.get("evidence")
        if not isinstance(evidence, dict):
            problems.append("adoption signature (method 'email'): "
                            "evidence object missing: adoption evidence "
                            "incomplete")
            return
        for field in ["from", "message_id", "body_digest"]:
            if not evidence.get(field):
                problems.append(f"adoption signature (method 'email'): "
                                f"evidence.{field} missing: adoption "
                                "evidence incomplete")
        for field in ["adopted_record_digest", "adopted_view_digest",
                      "adopted_artifact_digest"]:
            value = sig_obj.get(field)
            if not value:
                problems.append(f"adoption signature (method 'email'): "
                                f"{field} missing: adoption evidence "
                                "incomplete")
            elif (not isinstance(value, str) or len(value) != 64 or
                  any(c not in "0123456789abcdef" for c in value)):
                problems.append(f"adoption signature (method 'email'): "
                                f"{field} invalid SHA-256")
        # A historical email can bind the draft record/view while the
        # signed variant was generated later. Do not infer their linkage
        # from presence or rewrite the original claims. The artifact,
        # however, must be the exact same artifact in either variant.
        if (sig_obj.get("adopted_artifact_digest") and
                sig_obj["adopted_artifact_digest"] != adoption.get("artifact_digest")):
            problems.append("adoption signature (method 'email'): "
                            "artifact digest mismatch: adoption evidence "
                            "refers to another artifact")
    elif method == "ed25519":
        if not sig_obj.get("key_id"):
            problems.append("adoption signature (method 'ed25519'): "
                            "key_id missing: " + NOT_VERIFIED_CLAUSE)
            return
        pub_b64 = sig_obj.get("public_key")
        val_b64 = sig_obj.get("value")
        if not pub_b64:
            problems.append("adoption signature (method 'ed25519'): "
                            "public_key missing: " + NOT_VERIFIED_CLAUSE)
            return
        if not val_b64:
            problems.append("adoption signature (method 'ed25519'): "
                            "value missing: " + NOT_VERIFIED_CLAUSE)
            return
        try:
            pub_raw = base64.b64decode(pub_b64, validate=True)
            sig_raw = base64.b64decode(val_b64, validate=True)
        except (TypeError, ValueError):
            problems.append("adoption signature (method 'ed25519'): "
                            "public_key/value is not valid base64: "
                            + NOT_VERIFIED_CLAUSE)
            return
        if len(pub_raw) != 32 or len(sig_raw) != 64:
            problems.append("adoption signature (method 'ed25519'): "
                            "public_key must decode to 32 bytes and "
                            f"value to 64 bytes (got {len(pub_raw)} and "
                            f"{len(sig_raw)}): " + NOT_VERIFIED_CLAUSE)
            return
        try:
            from cryptography.exceptions import InvalidSignature
            from cryptography.hazmat.primitives.asymmetric.ed25519 import \
                Ed25519PublicKey
        except ImportError:
            problems.append("adoption signature (method 'ed25519'): the "
                            "'cryptography' library is not available, "
                            "so the signature cannot be checked: "
                            + NOT_VERIFIED_CLAUSE)
            return
        payload = adoption_signing_bytes(record)
        try:
            Ed25519PublicKey.from_public_bytes(pub_raw).verify(
                sig_raw, payload)
        except InvalidSignature:
            problems.append("adoption signature (method 'ed25519') does "
                            "not verify against the public key bound in "
                            "the record: " + NOT_VERIFIED_CLAUSE)
            return
        notes.append("adoption signature: Ed25519 signature verified "
                     "against the public key bound in the record "
                     "itself (a self-asserted key, D2 evidence level), "
                     "not an externally pinned identity")
    else:
        problems.append(f"adoption signature: unknown method "
                        f"{method!r}: " + NOT_VERIFIED_CLAUSE)


def compute_highlights(events):
    """The locked rule (decision D3): rule-chosen, not sender-chosen."""
    def pick(types):
        cands = [e for e in events if e.get("event_type") in types]
        if not cands:
            return None
        cands.sort(key=lambda e: (-WEIGHT_RANK.get(e.get("consequence_weight"), 0),
                                  e.get("seq", 0)))
        return cands[0].get("event_id")
    material = [e for e in events
                if e.get("consequence_weight") in ("decisive", "substantial")
                and e.get("decision") is not None]
    last = max(material, key=lambda e: e.get("seq", 0)).get("event_id") if material else None
    return {
        "most_important_correction_or_premise_change": pick(("correction", "premise_change")),
        "largest_rejection": pick(("rejection",)),
        "last_material_decision": last,
    }


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    record_path = argv[1]
    artifact_path = repo_dir = intoto_path = defence_path = view_path = None
    i = 2
    while i < len(argv):
        if argv[i] == "--artifact" and i + 1 < len(argv):
            artifact_path = argv[i + 1]; i += 2
        elif argv[i] == "--repo" and i + 1 < len(argv):
            repo_dir = argv[i + 1]; i += 2
        elif argv[i] == "--intoto" and i + 1 < len(argv):
            intoto_path = argv[i + 1]; i += 2
        elif argv[i] == "--defence" and i + 1 < len(argv):
            defence_path = argv[i + 1]; i += 2
        elif argv[i] == "--adoption-view" and i + 1 < len(argv):
            view_path = argv[i + 1]; i += 2
        else:
            print(f"unknown argument: {argv[i]}")
            return 2

    with open(record_path, "rb") as f:
        record = json.loads(f.read().decode("utf-8"))

    problems, notes = [], []

    # --- version ------------------------------------------------------------
    if record.get("record_version") != "genesis-record/0.2":
        problems.append(f"record_version is {record.get('record_version')!r}, "
                        "expected 'genesis-record/0.2'")
    if record.get("profile") != "code/0.2":
        problems.append(f"profile is {record.get('profile')!r}, expected 'code/0.2'")

    # --- required fields ------------------------------------------------------
    for field in CANONICAL_FIELDS + ENVELOPE_FIELDS:
        if field not in record:
            problems.append(f"missing canonical top-level field: {field}")
    for p in ["mandate.owner", "mandate.authorisation", "mandate.goal",
              "mandate.constraints", "mandate.initiating_input",
              "mandate.initiating_input_medium", "mandate.audience_and_context",
              "mandate.responsibility_scope", "mandate.recorded_at",
              "mandate.retrospective", "mandate.digest"]:
        require(record, p, problems)
    for p in ["artifact.type", "artifact.title", "artifact.repo.owner",
              "artifact.repo.name", "artifact.commit", "artifact.commit_binding",
              "artifact.files", "artifact.dependencies"]:
        require(record, p, problems)
    files = record.get("artifact", {}).get("files") or []
    if not files:
        problems.append("artifact.files is empty")
    for idx, fobj in enumerate(files):
        for key in ["path", "sha256", "git_blob_sha1", "size_bytes"]:
            if key not in fobj:
                problems.append(f"artifact.files[{idx}] missing: {key}")
    for p in ["genesis_trace.root_hash", "genesis_trace.event_count",
              "genesis_trace.events"]:
        require(record, p, problems)
    for p in ["verification.tests", "verification.rerun_instructions",
              "verification.known_limits"]:
        require(record, p, problems)
    for p in ["effect.baseline", "effect.result", "effect.monte_carlo"]:
        require(record, p, problems)
    contribs = require(record, "provenance.contributors", problems) or []
    for idx, c in enumerate(contribs):
        for key in ["kind", "name", "role", "contribution", "assertion_class"]:
            if key not in c:
                problems.append(f"provenance.contributors[{idx}] missing: {key}")
    for p in ["value.documented_effect", "value.not_produced"]:
        require(record, p, problems)
    for p in ["signature.status", "signature.record_digest",
              "signature.adoption.statement", "signature.adoption.artifact_digest",
              "signature.adoption.view_digest", "signature.adoption.view_ref",
              "signature.adoption.identity_binding.type",
              "signature.adoption.identity_binding.identity_assurance"]:
        require(record, p, problems)

    # --- observation coverage ---------------------------------------------------
    for p in ["observation_coverage.capture_sources",
              "observation_coverage.coverage_start",
              "observation_coverage.coverage_end",
              "observation_coverage.source_continuity",
              "observation_coverage.known_unobserved_channels"]:
        require(record, p, problems)
    oc = record.get("observation_coverage", {})
    if oc.get("capture_sources") is not None and not oc.get("capture_sources"):
        problems.append("observation_coverage.capture_sources is empty")

    # --- challenge terms ---------------------------------------------------------
    for p in ["challenge.scope", "challenge.terms"]:
        require(record, p, problems)
    if record.get("challenge", {}).get("scope") != "specific_events_only":
        problems.append("challenge.scope must be 'specific_events_only' "
                        "(decision D5: no general right to the full process log)")

    # --- mandate digest -------------------------------------------------------------
    mandate = record.get("mandate", {})
    if "digest" in mandate:
        core = {k: v for k, v in mandate.items() if k != "digest"}
        if sha256_hex(canon(core)) != mandate["digest"]:
            problems.append("mandate digest mismatch")

    # --- trace chain + 0.2 delta rule ------------------------------------------------
    trace = record.get("genesis_trace", {})
    events = trace.get("events") or []
    if trace.get("event_count") != len(events):
        problems.append(
            f"genesis_trace.event_count {trace.get('event_count')} != {len(events)} events")
    prev = None
    material_no = False
    for idx, e in enumerate(events):
        eid = e.get("event_id")
        if e.get("seq") != idx + 1:
            problems.append(f"event {idx}: seq {e.get('seq')} out of order")
        if e.get("prev_event_hash") != prev:
            problems.append(f"event {eid}: prev_event_hash breaks the chain")
        core = {k: v for k, v in e.items() if k != "event_hash"}
        if sha256_hex(canon(core)) != e.get("event_hash"):
            problems.append(f"event {eid}: event_hash mismatch")
        for key in ["event_id", "occurred_at", "actor_type", "event_type",
                    "summary", "consequence_weight", "visibility"]:
            if key not in e:
                problems.append(f"event {eid}: missing {key}")
        # 0.2 normative artifact_delta rule
        has_delta = "artifact_delta" in e and e.get("artifact_delta") is not None
        has_marker = e.get("no_artifact_effect") is True
        weight = e.get("consequence_weight")
        if has_delta and has_marker:
            problems.append(f"event {eid}: has BOTH artifact_delta and "
                            "no_artifact_effect marker (must be exactly one)")
        if weight in ("decisive", "substantial") and not has_delta and not has_marker:
            problems.append(
                f"event {eid}: {weight} event with neither artifact_delta nor "
                "an explicit no_artifact_effect marker (0.2 normative rule)")
        if has_marker and not e.get("no_artifact_effect_reason"):
            problems.append(f"event {eid}: no_artifact_effect marker without "
                            "no_artifact_effect_reason")
        if has_delta:
            d = e["artifact_delta"]
            if not isinstance(d, dict):
                problems.append(f"event {eid}: artifact_delta is not a "
                                "structured object (0.2 requires before/after "
                                "states, not free text)")
            else:
                for key in ["kind", "before", "after", "diff_ref",
                            "reconstruction_basis"]:
                    if key not in d:
                        problems.append(f"event {eid}: artifact_delta missing {key}")
                if d.get("reconstruction_basis") not in DELTA_BASES:
                    problems.append(
                        f"event {eid}: artifact_delta.reconstruction_basis "
                        f"{d.get('reconstruction_basis')!r} not in {DELTA_BASES}")
                for side in ["before", "after"]:
                    s = d.get(side)
                    if isinstance(s, dict):
                        for key in ["ref", "digest", "description"]:
                            if key not in s:
                                problems.append(
                                    f"event {eid}: artifact_delta.{side} missing {key}")
                    elif side in d:
                        problems.append(f"event {eid}: artifact_delta.{side} "
                                        "is not an object")
        if e.get("event_type") in ("rejection", "correction",
                                   "premise_change", "risk_downgrade"):
            material_no = True
        prev = e.get("event_hash")
    if events and trace.get("root_hash") != prev:
        problems.append("genesis_trace.root_hash != last event_hash")
    if events and not material_no:
        notes.append("trace contains no rejection/correction/premise_change/"
                     "risk_downgrade event (the 'no' rule: check the record "
                     "states explicitly that none occurred)")

    # --- highlights: recompute by the locked rule --------------------------------------
    hl = record.get("highlights", {})
    expected_hl = compute_highlights(events)
    for key, val in expected_hl.items():
        if hl.get(key) != val:
            problems.append(f"highlights.{key} is {hl.get(key)!r} but the "
                            f"locked rule selects {val!r} (highlights are "
                            "rule-chosen, not sender-chosen)")

    # --- three assurance dimensions -------------------------------------------------------
    assurance = record.get("assurance", {})
    for legacy in ["level", "verification_strength", "basis"]:
        if legacy in assurance:
            problems.append(f"assurance.{legacy} is a 0.1 leftover: 0.2 "
                            "requires the three separate dimensions")
    if "defence" in assurance or "defence" in assurance.get("trace_assurance", {}):
        problems.append("defence found inside assurance: defence is a "
                        "separate appended object, never part of trace "
                        "assurance (0.2, decision D4)")
    ta = assurance.get("trace_assurance", {})
    if ta.get("level") not in ["G0", "G1", "G2", "G3", "G4"]:
        problems.append(f"trace_assurance.level {ta.get('level')!r} not in G0-G4")
    if not ta.get("basis"):
        problems.append("trace_assurance.basis missing")
    av = assurance.get("artifact_verification", {})
    if av.get("level") not in ["V0", "V1", "V2", "V3", "V4"]:
        problems.append(f"artifact_verification.level {av.get('level')!r} "
                        "not in V0-V4")
    if not av.get("basis"):
        problems.append("artifact_verification.basis missing")

    # --- record digest ---------------------------------------------------------------------
    sig = record.get("signature", {})
    if sig.get("record_digest"):
        core = {k: v for k, v in record.items() if k != "signature"}
        if sha256_hex(canon(core)) != sig["record_digest"]:
            problems.append("signature.record_digest mismatch")

    # --- adoption / signature ------------------------------------------------------------------
    adoption = sig.get("adoption", {})
    art_digest = (files[0].get("sha256") if files else None)
    if adoption.get("artifact_digest") != art_digest:
        problems.append("adoption.artifact_digest != artifact file sha256")
    ib = adoption.get("identity_binding", {})
    if ib.get("type") not in IDENTITY_TYPES:
        problems.append(f"adoption.identity_binding.type {ib.get('type')!r} "
                        f"not in {IDENTITY_TYPES}")
    if ib.get("type") == "self_signed" and ib.get("identity_assurance") != "self_asserted":
        problems.append("self-signed identity binding must carry "
                        "identity_assurance 'self_asserted' (decision D2)")
    status = sig.get("status")
    if status == "UNSIGNED_DRAFT":
        if adoption.get("signature") is not None:
            problems.append("status UNSIGNED_DRAFT but adoption.signature is set")
        notes.append("adoption is UNSIGNED: this record is a draft; its "
                     "adoption has not happened")
        if not sig.get("signing_instructions"):
            problems.append("unsigned record without signing_instructions")
    elif status == "SIGNED":
        if not adoption.get("signature"):
            problems.append("status SIGNED but adoption.signature missing")
        if not adoption.get("adopted_at"):
            problems.append("status SIGNED but adoption.adopted_at missing")
        if adoption.get("signature"):
            check_adoption_signature(record, problems, notes)
    else:
        problems.append(f"unknown signature.status: {status!r}")

    # --- adoption view binding ---------------------------------------------------------------------
    if view_path:
        with open(view_path, "rb") as f:
            view_bytes = f.read()
        if sha256_hex(view_bytes) != adoption.get("view_digest"):
            problems.append("adoption view SHA-256 != signature.adoption."
                            "view_digest (the signed view must be the "
                            "rendered view)")
        else:
            notes.append("adoption view digest matches "
                         "signature.adoption.view_digest")
    else:
        notes.append("adoption view NOT CHECKED (no --adoption-view given)")

    # --- defence object --------------------------------------------------------------------------------
    defence_status = None
    if defence_path:
        with open(defence_path, "rb") as f:
            defence = json.loads(f.read().decode("utf-8"))
        defence_status = defence.get("status")
        if defence.get("object_version") != "genesis-defence/0.2":
            problems.append("defence: object_version is not genesis-defence/0.2")
        if defence.get("record_id") != record.get("record_id"):
            problems.append("defence: record_id does not match this record")
        if defence.get("record_digest") != sig.get("record_digest"):
            problems.append("defence: record_digest does not match this "
                            "record's record_digest")
        if defence_status not in DEFENCE_STATUSES:
            problems.append(f"defence: status {defence_status!r} not in "
                            f"{DEFENCE_STATUSES}")
        if defence.get("artifact_digest") != art_digest:
            problems.append("defence: artifact_digest != artifact file sha256")
    else:
        notes.append("defence object NOT CHECKED (no --defence given); "
                     "defence status lives only in the appended object")

    # --- limitation line, verbatim, status-dependent variant (SPEC §3.9) --------------------------------
    # The line speaks of "a signed adoption"; on an UNSIGNED_DRAFT record
    # that sentence is false. The variant is selected by signature.status:
    # draft variant required while unsigned, signed variant only when the
    # record is SIGNED (status consistency for the signature itself is
    # enforced in the adoption block above).
    lim = record.get("limitations", {})
    if status == "SIGNED":
        exp_en, exp_no, variant = LIMIT_EN_SIGNED, LIMIT_NO_SIGNED, "signed"
    else:
        exp_en, exp_no, variant = LIMIT_EN_DRAFT, LIMIT_NO_DRAFT, "draft"
    if lim.get("limitation_line_en") != exp_en:
        problems.append(f"limitation_line_en missing or not the verbatim "
                        f"{variant} variant required for signature status "
                        f"{status!r} (SPEC 3.9: the limitation line is "
                        f"status-dependent)")
    if lim.get("limitation_line_no") != exp_no:
        problems.append(f"limitation_line_no missing or not the verbatim "
                        f"{variant} variant required for signature status "
                        f"{status!r} (SPEC 3.9)")
    if lim.get("limitation_line_en") == exp_en and \
            lim.get("limitation_line_no") == exp_no:
        notes.append(f"limitation line: {variant} variant, as required for "
                     f"signature status {status}")
    if not lim.get("not_proven"):
        problems.append("limitations.not_proven missing or empty")

    # --- artifact bytes -------------------------------------------------------------------------------------
    if artifact_path:
        with open(artifact_path, "rb") as f:
            data = f.read()
        if sha256_hex(data) != art_digest:
            problems.append("artifact file SHA-256 != record artifact digest")
        else:
            notes.append("artifact SHA-256 matches the record")
        if files and git_blob_sha1(data) != files[0].get("git_blob_sha1"):
            problems.append("artifact git blob SHA-1 != record git_blob_sha1")
        else:
            notes.append("artifact git blob SHA-1 matches the record")
        if files and len(data) != files[0].get("size_bytes"):
            problems.append("artifact size_bytes mismatch")
    else:
        notes.append("artifact bytes NOT CHECKED (no --artifact given)")

    # --- commit existence --------------------------------------------------------------------------------------
    commit = record.get("artifact", {}).get("commit")
    if repo_dir and commit:
        r = subprocess.run(["git", "-C", repo_dir, "cat-file", "-t", commit],
                           capture_output=True, text=True)
        if r.returncode != 0 or r.stdout.strip() != "commit":
            problems.append(f"commit {commit} not found in --repo clone")
        else:
            notes.append(f"commit {commit[:12]}… exists in the given clone")
    else:
        notes.append("commit existence NOT CHECKED (no --repo clone given); "
                     "rely on artifact.commit_binding claim class")

    # --- in-toto expression ---------------------------------------------------------------------------------------
    if intoto_path:
        with open(intoto_path, "rb") as f:
            stmt = json.loads(f.read().decode("utf-8"))
        if stmt.get("_type") != "https://in-toto.io/Statement/v1":
            problems.append("intoto: _type is not https://in-toto.io/Statement/v1")
        if stmt.get("predicateType") != "https://reht.dev/attestations/genesis/v0":
            problems.append("intoto: predicateType is not the Genesis predicate "
                            "(https://reht.dev/attestations/genesis/v0)")
        subjects = stmt.get("subject") or []
        if len(subjects) != 1:
            problems.append(f"intoto: expected exactly 1 subject, got {len(subjects)}")
        else:
            subj_digest = (subjects[0].get("digest") or {}).get("sha256")
            if subj_digest != art_digest:
                problems.append("intoto: subject digest != artifact digest in "
                                "the Genesis payload")
            else:
                notes.append("intoto: subject digest matches the artifact "
                             "digest in the Genesis payload")
            if files and (subjects[0].get("digest") or {}).get("gitblob") != files[0].get("git_blob_sha1"):
                problems.append("intoto: subject gitblob != artifact git_blob_sha1")
            if subjects[0].get("name") != (files[0].get("path") if files else None):
                problems.append("intoto: subject name != artifact file path")
        pred = stmt.get("predicate") or {}
        if pred.get("record_id") != record.get("record_id"):
            problems.append("intoto: predicate is not this record (record_id differs)")
        elif pred.get("record_version") != record.get("record_version"):
            problems.append("intoto: predicate record_version differs from "
                            "the standalone record")
        else:
            notes.append("intoto: predicate is this Genesis record")
    else:
        notes.append("intoto expression NOT CHECKED (no --intoto given)")

    # --- report --------------------------------------------------------------------------------------------------------
    print(f"record: {record.get('record_id')}  profile: {record.get('profile')}")
    print(f"artifact: {record.get('artifact', {}).get('title')}")
    print("three-dimension status (never blended):")
    print(f"  trace_assurance: {ta.get('level')}")
    print(f"  artifact_verification: {av.get('level')}")
    print(f"  defence: {defence_status if defence_status else 'NOT CHECKED (separate object)'}")
    print(f"signature status: {status}")
    for n in notes:
        print(f"  note: {n}")
    if problems:
        print("PROBLEMS:")
        for p in problems:
            print(f"  - {p}")
    else:
        print("structure, digests and chain: OK (internally consistent per spec)")
    print("NOT PROVEN by this record (per its limitations block):")
    for item in lim.get("not_proven", []):
        print(f"  - {item}")
    print("NOT PROVEN by any genesis record: depth of thought, factual "
          "correctness, comprehension. No trace_assurance level is evidence "
          "of understanding (ENTP). Comprehension may be tested through "
          "the separate defence process.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
