#!/usr/bin/env python3
"""genesis_capture.py — Genesis Capture v0: prospective capture for
genesis-record/0.2 (code profile). NOT a new record format: this tool is
the workflow that produces a 0.2 record *while the work happens*, so the
record's steering events carry real before/after artifact bindings
instead of retrospective reconstruction.

The flow (SPEC-KODE-v0.md is the record spec; this is the process):

  1. init      — the mandate object is authored FIRST, before any code
                 change. init locks its digest, the base commit and the
                 capture sources (the record's observation_coverage
                 opens here), and snapshots the tracked files' digests.
  2. receipt   — register a test-run receipt at the current state:
                 command, exit code, output digest. Receipts bind a
                 decision to the tests run at its intermediate state.
  3. event     — register a material decision checkpoint AFTER its code
                 change and tests: the tool diffs the tracked files
                 against the previous snapshot, stores the patch bundle,
                 builds the structured artifact_delta (before state ->
                 causal delta -> after state) and appends the event to
                 the hash-chained trace (trace.jsonl) BEFORE the next
                 material decision is taken.
  4. anchor    — after the checkpoint bundle (trace + patches + the
                 after-state files) is pushed to the checkpoint branch
                 on the remote, record the anchor: checkpoint commit SHA
                 and the remote's timestamp. Anchoring during the work —
                 before the final result is known — is what separates
                 G3 from G2.
  5. finalize  — assemble the genesis-record/0.2 record from the session
                 (trace events + anchor map + a meta file for the
                 record's prose sections), render the adoption view and
                 emit the defence object. Adoption is UNSIGNED_DRAFT:
                 this tool never signs for the owner.

Causal history without commit noise: intermediate states live on a
dedicated checkpoint branch (refs/heads/genesis-capture/<job>) as real
Git objects; the shipped PR stays clean. The merge is only the last
transition in an already-existing causal chain.

Stdlib only. Session layout:
  <session>/ mandate.locked.json  session.json  state.json
             trace.jsonl          anchors.json  receipts/*.json
             patches/ev-NN/*.patch  meta.json (for finalize)
"""
import argparse
import difflib
import hashlib
import json
import sys
import uuid
from datetime import datetime
from pathlib import Path

SESSION_FILES = ("mandate.locked.json", "session.json", "state.json",
                 "trace.jsonl", "anchors.json")


def canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_blob_sha1(b: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def dump(obj, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def load(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def file_state(workdir: Path, rel: str) -> dict:
    p = workdir / rel
    if not p.exists():
        return {"path": rel, "present": False, "sha256": None,
                "git_blob_sha1": None, "size_bytes": None}
    data = p.read_bytes()
    return {"path": rel, "present": True, "sha256": sha256_hex(data),
            "git_blob_sha1": git_blob_sha1(data), "size_bytes": len(data)}


def snapshot(workdir: Path, rels) -> dict:
    return {rel: file_state(workdir, rel) for rel in rels}


# ------------------------------------------------------------------ init
def cmd_init(a):
    sdir = Path(a.session)
    if (sdir / "session.json").exists():
        sys.exit(f"session already exists: {sdir}")
    mandate = load(Path(a.mandate))
    if "digest" in mandate:
        sys.exit("mandate file must not carry a digest; init computes it")
    digest = sha256_hex(canon(mandate))
    locked = dict(mandate)
    locked["digest"] = digest
    workdir = Path(a.workdir).resolve()
    rels = [r.strip() for r in a.files.split(",") if r.strip()]
    session = {
        "tool": "genesis-capture/0",
        "session_id": "urn:uuid:" + str(uuid.uuid4()),
        "job": a.job,
        "repo": a.repo,
        "base_sha": a.base_sha,
        "workdir": str(workdir),
        "tracked_files": rels,
        "mandate_digest": digest,
        "coverage_start": now_iso(),
        "capture_sources": [
            {"source": "genesis-capture session (this directory): mandate, "
                       "hash-chained trace, patch bundles, test receipts",
             "kind": "process_log", "assertion_class": "signed_by_tool"},
            {"source": f"checkpoint branch genesis-capture/{a.job} in "
                       f"{a.repo} (GitHub): one commit per checkpoint, "
                       "pushed before the next material decision",
             "kind": "repository_record", "assertion_class": "gathered_log"},
            {"source": "local pytest runs at each checkpoint state, "
                       "registered as receipts with output digests",
             "kind": "process_log", "assertion_class": "gathered_log"},
        ],
        "created_at": now_iso(),
    }
    sdir.mkdir(parents=True, exist_ok=True)
    dump(locked, sdir / "mandate.locked.json")
    dump(session, sdir / "session.json")
    dump({"states": snapshot(workdir, rels), "at": now_iso()},
         sdir / "state.json")
    dump([], sdir / "anchors.json")
    (sdir / "trace.jsonl").write_text("", encoding="utf-8")
    print(f"session opened: {session['session_id']}")
    print(f"mandate digest: {digest}")
    print(f"base: {a.repo}@{a.base_sha}")
    print("tracked:", ", ".join(rels))


# ------------------------------------------------------------------ receipt
def cmd_receipt(a):
    sdir = Path(a.session)
    session = load(sdir / "session.json")
    state = load(sdir / "state.json")
    out = Path(a.output).read_bytes() if a.output else b""
    rdir = sdir / "receipts"
    rdir.mkdir(exist_ok=True)
    n = len(list(rdir.glob("*.json"))) + 1
    receipt = {
        "receipt_id": f"rc-{n:02d}",
        "label": a.label,
        "command": a.cmd,
        "exit_code": a.exit,
        "output_sha256": sha256_hex(out),
        "output_bytes": len(out),
        "recorded_at": now_iso(),
        "state": state["states"],
    }
    name = f"{n:02d}-{a.label}.json"
    dump(receipt, rdir / name)
    print(f"receipt written: receipts/{name} sha256={sha256_hex(canon(receipt))}")


# ------------------------------------------------------------------ event
def read_trace(sdir: Path):
    events = []
    for line in (sdir / "trace.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            events.append(json.loads(line))
    return events


def cmd_event(a):
    sdir = Path(a.session)
    session = load(sdir / "session.json")
    workdir = Path(session["workdir"])
    rels = session["tracked_files"]
    prev_state = load(sdir / "state.json")["states"]
    cur_state = snapshot(workdir, rels)
    events = read_trace(sdir)
    seq = len(events) + 1
    eid = f"ev-{seq:02d}"

    changed = [r for r in rels
               if prev_state[r]["sha256"] != cur_state[r]["sha256"]]
    delta = None
    no_effect = a.no_artifact_effect
    if changed and no_effect:
        sys.exit("tracked files changed but --no-artifact-effect was given; "
                 "register the delta instead")
    if changed:
        pdir = sdir / "patches" / eid
        pdir.mkdir(parents=True, exist_ok=True)
        patch_digests = {}
        for rel in changed:
            before_p = Path(a.before_dir) / rel if a.before_dir else None
            before_lines = []
            if before_p and before_p.exists():
                before_lines = before_p.read_text(
                    encoding="utf-8").splitlines(keepends=True)
            after_p = workdir / rel
            after_lines = after_p.read_text(
                encoding="utf-8").splitlines(keepends=True) \
                if after_p.exists() else []
            diff = "".join(difflib.unified_diff(
                before_lines, after_lines,
                fromfile=f"a/{rel}", tofile=f"b/{rel}"))
            pname = rel.replace("/", "__") + ".patch"
            (pdir / pname).write_text(diff, encoding="utf-8", newline="\n")
            patch_digests[rel] = sha256_hex(diff.encode("utf-8"))
        primary = rels[0]
        b, af = prev_state[primary], cur_state[primary]
        delta = {
            "kind": "code_change",
            "before": {
                "ref": f"{primary} @ checkpoint {seq - 1} "
                       f"({'base ' + session['base_sha'][:8] if seq == 1 else 'previous event'})",
                "digest": ("sha256:" + b["sha256"]) if b["sha256"] else None,
                "description": a.before_desc or
                    ("file absent" if not b["present"] else
                     f"git blob {b['git_blob_sha1']}"),
            },
            "after": {
                "ref": f"{primary} @ checkpoint {seq} "
                       f"(genesis-capture/{session['job']})",
                "digest": ("sha256:" + af["sha256"]) if af["sha256"] else None,
                "description": a.after_desc or
                    f"git blob {af['git_blob_sha1']}; changed files: "
                    + ", ".join(changed),
            },
            "diff_ref": f"capture session patches/{eid}/ (patch sha256: "
                        + "; ".join(f"{k}={v}" for k, v in
                                    sorted(patch_digests.items()))
                        + f"); anchored on branch genesis-capture/"
                          f"{session['job']}, checkpoint {seq}",
            "reconstruction_basis": "git_history",
            "description": a.delta_desc or "",
        }
    elif not no_effect:
        sys.exit("no tracked file changed and no --no-artifact-effect "
                 "marker: a material event must carry one or the other")

    event = {
        "seq": seq,
        "event_id": eid,
        "prev_event_hash": events[-1]["event_hash"] if events else None,
        "occurred_at": now_iso(),
        "actor_type": a.actor_type,
        "actor_id": a.actor_id,
        "event_type": a.type,
        "summary": a.summary,
        "rationale": a.rationale,
        "decision": a.decision,
        "consequence": a.consequence,
        "consequence_weight": a.weight,
        "input_refs": [s for s in (a.input_refs or "").split(",") if s],
        "output_refs": [s for s in (a.output_refs or "").split(",") if s],
        "visibility": "public",
    }
    if a.receipt:
        event["output_refs"].append(f"test receipt {a.receipt}")
    if delta is not None:
        event["artifact_delta"] = delta
    if no_effect:
        event["no_artifact_effect"] = True
        event["no_artifact_effect_reason"] = a.no_effect_reason
    event["event_hash"] = sha256_hex(canon(
        {k: v for k, v in event.items()}))
    with open(sdir / "trace.jsonl", "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
    dump({"states": cur_state, "at": now_iso()}, sdir / "state.json")
    print(f"event appended: {eid} hash={event['event_hash']}")
    print(f"changed files: {changed if changed else '(none)'}")


# ------------------------------------------------------------------ anchor
def cmd_anchor(a):
    sdir = Path(a.session)
    anchors = load(sdir / "anchors.json")
    anchors.append({"upto_event": a.upto, "commit": a.commit,
                    "remote": a.remote, "remote_at": a.remote_at,
                    "recorded_at": now_iso()})
    dump(anchors, sdir / "anchors.json")
    print(f"anchor recorded: {a.upto} -> {a.commit} @ {a.remote_at}")


# ------------------------------------------------------------------ finalize
def cmd_finalize(a):
    sdir = Path(a.session)
    session = load(sdir / "session.json")
    mandate = load(sdir / "mandate.locked.json")
    meta = load(Path(a.meta))
    events = read_trace(sdir)
    for extra in meta.get("closing_events", []):
        extra = dict(extra)
        extra["seq"] = len(events) + 1
        extra["prev_event_hash"] = events[-1]["event_hash"] if events else None
        extra["event_hash"] = sha256_hex(canon(extra))
        events.append(extra)
    record = {
        "record_version": "genesis-record/0.2",
        "profile": "code/0.2",
        "record_id": meta["record_id"],
        "created_at": now_iso(),
        "mandate": mandate,
        "artifact": meta["artifact"],
        "genesis_trace": {
            "root_hash": events[-1]["event_hash"] if events else None,
            "event_count": len(events),
            "events": events,
        },
        "verification": meta["verification"],
        "effect": meta["effect"],
        "provenance": meta["provenance"],
        "value": meta["value"],
        "limitations": meta["limitations"],
        "assurance": meta["assurance"],
        "observation_coverage": meta["observation_coverage"],
        "highlights": meta["highlights"],
        "challenge": {
            "scope": "specific_events_only",
            "full_log_disclosure": False,
            "terms": "A receiver may challenge specific events in this "
                     "record, identified by event_id; a concrete dispute "
                     "must identify the claim in the event that is "
                     "challenged. There is no general right to the full "
                     "process log.",
        },
        "defence_ref": {
            "object_version": "genesis-defence/0.2",
            "ref": meta["defence_ref"],
            "binding": "The defence object binds to this record by "
                       "record_id and record_digest; defence is a "
                       "separate appended object, never part of trace "
                       "assurance.",
        },
    }
    outdir = Path(a.out)
    outdir.mkdir(parents=True, exist_ok=True)
    # adoption view first (renderer imported from the genesis package)
    sys.path.insert(0, str(Path(a.genesis_pkg)))
    import render_adoption_view as rav
    view_text = rav.render(record)
    view_name = meta["view_ref"]
    (outdir / view_name).write_text(view_text, encoding="utf-8",
                                    newline="\n")
    view_digest = sha256_hex(view_text.encode("utf-8"))
    art_digest = record["artifact"]["files"][0]["sha256"]
    record["signature"] = {
        "status": "UNSIGNED_DRAFT",
        "record_digest": None,  # filled below
        "adoption": {
            "statement_version": "adoption/0.2",
            "statement": "I have reviewed this exact version, I adopt it "
                         "as my contribution, and I take responsibility "
                         "for its content. I have used the contributors "
                         "listed in this record's provenance. I will "
                         "explain and defend the material choices, or "
                         "accept that the contribution is treated as "
                         "insufficiently supported if I cannot.",
            "artifact_digest": art_digest,
            "adopted_at": None,
            "signature": None,
            "identity_binding": meta["identity_binding"],
            "view_ref": view_name,
            "view_digest": view_digest,
        },
        "evidence_object_digests": meta.get("evidence_object_digests", []),
        "signing_instructions": meta["signing_instructions"],
    }
    core = {k: v for k, v in record.items() if k != "signature"}
    record["signature"]["record_digest"] = sha256_hex(canon(core))
    dump(record, outdir / a.record_name)
    # in-toto expression
    f0 = record["artifact"]["files"][0]
    stmt = {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"name": f0["path"],
                     "digest": {"sha256": f0["sha256"],
                                "gitblob": f0["git_blob_sha1"]}}],
        "predicateType": "https://reht.dev/attestations/genesis/v0",
        "predicate": record,
    }
    dump(stmt, outdir / (Path(a.record_name).stem + ".intoto.json"))
    # defence object
    defence = {
        "object_version": "genesis-defence/0.2",
        "record_id": record["record_id"],
        "record_digest": record["signature"]["record_digest"],
        "artifact_digest": art_digest,
        "status": "NOT_REQUESTED",
        "requested_by": None, "requested_at": None,
        "questions": [], "responses": [], "outcome_recorded_at": None,
    }
    dump(defence, outdir / meta["defence_ref"])
    print(f"record written: {outdir / a.record_name}")
    print(f"record_digest: {record['signature']['record_digest']}")
    print(f"view_digest: {view_digest}")
    print(f"events: {len(events)}  root: {record['genesis_trace']['root_hash']}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    q = sub.add_parser("init")
    q.add_argument("session"); q.add_argument("--mandate", required=True)
    q.add_argument("--repo", required=True); q.add_argument("--base-sha", required=True)
    q.add_argument("--job", required=True); q.add_argument("--workdir", required=True)
    q.add_argument("--files", required=True)
    q.set_defaults(fn=cmd_init)

    q = sub.add_parser("receipt")
    q.add_argument("session"); q.add_argument("--label", required=True)
    q.add_argument("--cmd", required=True); q.add_argument("--output")
    q.add_argument("--exit", type=int, required=True)
    q.set_defaults(fn=cmd_receipt)

    q = sub.add_parser("event")
    q.add_argument("session")
    q.add_argument("--type", required=True); q.add_argument("--weight", required=True)
    q.add_argument("--actor-type", required=True); q.add_argument("--actor-id", required=True)
    q.add_argument("--summary", required=True); q.add_argument("--rationale", required=True)
    q.add_argument("--decision"); q.add_argument("--consequence", required=True)
    q.add_argument("--input-refs"); q.add_argument("--output-refs")
    q.add_argument("--receipt")
    q.add_argument("--before-dir", help="directory holding the BEFORE copies "
                                        "of tracked files (for patch generation)")
    q.add_argument("--before-desc"); q.add_argument("--after-desc")
    q.add_argument("--delta-desc")
    q.add_argument("--no-artifact-effect", action="store_true")
    q.add_argument("--no-effect-reason")
    q.set_defaults(fn=cmd_event)

    q = sub.add_parser("anchor")
    q.add_argument("session"); q.add_argument("--upto", required=True)
    q.add_argument("--commit", required=True); q.add_argument("--remote", required=True)
    q.add_argument("--remote-at", required=True)
    q.set_defaults(fn=cmd_anchor)

    q = sub.add_parser("finalize")
    q.add_argument("session"); q.add_argument("--meta", required=True)
    q.add_argument("--out", required=True); q.add_argument("--record-name", required=True)
    q.add_argument("--genesis-pkg", required=True,
                   help="directory containing render_adoption_view.py")
    q.set_defaults(fn=cmd_finalize)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
