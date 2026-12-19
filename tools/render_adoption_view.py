#!/usr/bin/env python3
"""render_adoption_view.py — deterministic adoption view for a Genesis record.

Renders the adoption_view defined in SPEC-KODE-v0.md §3.12 (genesis-record/0.2):
the exact human-readable view the adopter reviews and approves. The adoption
signature binds the SHA-256 of this rendering's bytes together with the
artifact digest.

Deterministic by construction: fixed section order, fixed headings, record
order for lists, trace order (seq) for events, no timestamps, no locale, no
signature-block content (the view must not depend on the signature that binds
it). Same record -> same bytes -> same digest.

Usage:
  python3 render_adoption_view.py RECORD.json OUTPUT.md
"""
import hashlib
import json
import sys


def lines_for_event(e):
    return f"- {e['event_id']} [{e['event_type']}, {e['consequence_weight']}] {e['summary']}"


def render(record):
    m = record["mandate"]
    a = record["artifact"]
    events = record["genesis_trace"]["events"]
    v = record["verification"]
    lim = record["limitations"]
    prov = record["provenance"]["contributors"]
    assur = record["assurance"]

    out = []
    out.append("# Adoption view — Genesis record (genesis-record/0.2)")
    out.append("")
    out.append(f"Record: {record['record_id']}")
    out.append("This view is rendered deterministically from the Genesis record "
               "by render_adoption_view.py. It is the exact view the adopter "
               "approves; the adoption signature binds this view's digest "
               "together with the artifact digest.")
    out.append("")
    out.append("## Mandate")
    out.append(f"Owner: {m['owner']}")
    out.append(f"Authorisation: {m['authorisation']}")
    out.append(f"Goal: {m['goal']}")
    out.append("Constraints:")
    for c in m["constraints"]:
        out.append(f"- {c}")
    out.append("")
    out.append("## Artifact")
    out.append(f"Title: {a['title']}")
    out.append(f"Repo: {a['repo']['owner']}/{a['repo']['name']}")
    out.append(f"Commit: {a['commit']}")
    out.append("Files:")
    for f in a["files"]:
        out.append(f"- {f['path']} — sha256 {f['sha256']} — git blob {f['git_blob_sha1']}")
    out.append("")
    out.append("## Decisive choices")
    for e in events:
        if e["consequence_weight"] == "decisive":
            out.append(lines_for_event(e))
    out.append("")
    out.append("## Most important rejections")
    for e in events:
        if e["event_type"] == "rejection":
            out.append(lines_for_event(e))
    out.append("")
    out.append("## Verification")
    for t in v["tests"]:
        r = t["result"]
        out.append(f"- {t['name']}: {r['passed']}/{r['total']} passed, "
                   f"{r['failed']} failed — command: {t['command']}")
    av = assur["artifact_verification"]
    out.append(f"- Artifact verification level: {av['level']} — {av['basis']}")
    tl = assur["trace_assurance"]
    out.append(f"- Trace assurance level: {tl['level']} (anchoring/contemporaneity "
               "of the trace only; never evidence of understanding)")
    out.append("")
    out.append("## Limitations")
    out.append(lim["limitation_line_en"])
    out.append(lim["limitation_line_no"])
    out.append("Not proven by this record:")
    for item in lim["not_proven"]:
        out.append(f"- {item}")
    out.append("")
    out.append("## Contributors")
    for c in prov:
        out.append(f"- {c['kind']} — {c['name']} — {c['role']}")
    out.append("")
    return "\n".join(out)


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    with open(argv[1], "rb") as f:
        record = json.loads(f.read().decode("utf-8"))
    text = render(record)
    with open(argv[2], "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    print(f"adoption view written to {argv[2]}")
    print(f"view sha256: {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
