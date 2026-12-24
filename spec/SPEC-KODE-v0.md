# Genesis Record — Code Profile (genesis-record/0.2)

**Core definition (locked by njål, 2026-12-19):**

> **Genesis = verifiserbar tilblivelsesproveniens for et artefakt.**

Genesis is **not** authorship, **not** copyright, and **not** AI detection. The governing question is not *"who wrote this?"* but:

> **«Hvordan ble dette artefaktet til, under hvilket mandat, gjennom hvilke beslutninger, med hvilken verifikasjon, og med hvilken dokumentert effekt?»**

**Direction (locked by njål, 2026-12-19 15:44 CET):**

> **Genesis binder beslutningsårsaken til det etterprøvbare resultatet.**
>
> **Mandat → styringsvalg → konsekvens → artefakt → verifikasjon → effekt → adopsjon.**

That chain is the whole design. Every field in this profile exists to bind one link of it; nothing is added that does not. Scope is explicitly **not** expanded: no market mechanisms, no reputation scoring, no AI detection (see §7).

**Essence (njål, 2026-12-20; corrected by njål 2026-12-20, see the correction note below):**

> «Et verifiserbart artefakt beviser ikke ærlighet. Det gjør det utleverte arbeidet etterprøvbart, med sine begrensninger synlige, og det er nettopp det som kan kreves og kontrolleres.»

Recordet gjør det utleverte arbeidet uavhengig etterprøvbart. Det beviser ikke at utleveringen er fullstendig, at bidragsyterne var ærlige, eller at innholdet er sant.

**Korreksjon, 2026-12-20 (njål):** Essenslinjen hevdet opprinnelig at et etterprøvbart artefakt beviser ærlighet. Påstanden er trukket tilbake. En signert og forankret post kan fortsatt inneholde bevisste utelatelser og uriktige opplysninger. Genesis beviser ikke ærlighet; det gjør utlevert arbeid uavhengig etterprøvbart, med begrensningene synlige.

**Format:** `genesis-record/0.2`, profile `code/0.2`. **Date:** 2026-12-19. **Status:** profile with one worked example. Not a standard, not deployed infrastructure.
**Design basis:** `reports/2026-12-19/tilblivelsesbevis/UNDERSOKELSE.md` in nsolland/Index (schema `genesis-record/0.1`, assurance levels G0–G4, proof boundaries, limitation line) and njål's locked 0.2 direction of 2026-12-19 15:44 CET (decision log, §8).
**This copy:** `genesis/SPEC-KODE-v0.md` in nsolland/traxin — the home repository of the worked example's artifact (`src/traxin/compute_exchange.py`). The package also lives in nsolland/Index at `reports/2026-12-19/tilblivelsesbevis-v0-kode/`.
**Scope decision (njål, 2026-12-19):** the code profile comes first, because code has the richest, most reproducible evidence. WIMSE / mailing-list and scholarly-work profiles are **later profiles of the same primitive**, not the current target (decision D1, §8).
**Version history:** `genesis-record/0.1` (code profile v0) → `genesis-record/0.2` (this document). The 0.2 changes are listed in §9; the worked example is the same record, revised in format, not a new record.

---

## 1. The key property: the record points, it does not contain the truth

> **The Genesis record does not contain the truth; it POINTS to evidence that can falsify it.**

Every load-bearing claim in the record is a pointer to something a receiver can independently check — and potentially refute:

- the **commit exists** in the named repository and contains the artifact at the stated digest;
- the **test can be re-run** at that commit, with the stated command, and can fail;
- the **receipt can be verified** against the system that issued it;
- the **baseline can be reconstructed** and the comparison re-derived;
- an **external replication can contradict the claim**.

A record whose claims cannot be falsified in this way is a narrative, not a Genesis record.

**Forgery asymmetry.** A false *narrative* is cheap: anyone can write a plausible story about how an artifact came to be. But a complete, consistent chain — code, commits, tests, runtime results, independent receipts, and measurable effect, all cross-referencing each other and all surviving re-checks — is **increasingly expensive to fabricate**, and the cost grows with every independent system the chain touches. Genesis does not make forgery impossible. It moves the receiver's question from "does this story sound right?" to "which link in this chain breaks when I pull on it?" — and makes sure there are links to pull.

This is also why the record never issues a "human", "understanding", or "truth" status (§3.10): evidence for integrity, order, and adoption does not transfer to evidence for depth, correctness, or comprehension (ENTP).

## 2. Canonical top-level fields

A Genesis record (code profile) has exactly these canonical top-level fields, plus a small envelope (`record_version`, `profile`, `record_id`, `created_at`, `revised_at`, `revision`, `assurance`, `limitations`, `defence_ref`):

| Field | Content |
|---|---|
| **`mandate`** | `owner`, `authorisation`, `goal`, `constraints` — who owned the work, what authorised it, what it was for, and the boundaries it ran under. Plus the initiating input as actually given. |
| **`artifact`** | `repo`, `commit`/SHA, `files` (with digests), `dependencies` — the exact artifact version the record is about. |
| **`genesis_trace`** | Material choices, rejected alternatives, steering interventions — the hash-linked event chain, consequence-weighted, with normative consequence binding (§3.3.1). |
| **`verification`** | Tests, CI, adversarial tests, signed receipts, independent verifier / replication. |
| **`effect`** | Baseline → result, measurements, simulation / Monte Carlo where relevant. |
| **`provenance`** | Which models, humans, tools, and external sources actually contributed — each marked with its claim class. |
| **`value`** | Documented produced effect/value — **not claimed value**. Includes what was *not* produced. |
| **`signature`** | Hash/signature over the Genesis record itself and the referenced evidence objects; includes the responsible human's adoption of the exact artifact version and of the deterministic adoption view (§3.8, §3.12). |
| **`observation_coverage`** | *(0.2)* What the producer actually observed: capture sources, coverage window, source continuity, known unobserved channels (§3.11). Never a completeness claim. |
| **`highlights`** | *(0.2)* The rule-chosen highlighted events (§3.13). Chosen by rule, never by the sender. |
| **`challenge`** | *(0.2)* The terms under which a receiver may challenge specific events (§3.14). |
| **`assurance`** | *(0.2, restructured)* Two of the three separate dimensions: `trace_assurance` (G0–G4) and `artifact_verification` (V0–V4). The third dimension, `defence`, lives **only** in the separate appended defence object (§3.10). |
| **`defence_ref`** | *(0.2)* A by-name reference to the appended defence object. The defence object binds to the record by digest; the record never absorbs defence outcomes. |

### 2.1 Canonicalisation and digests (normative)

- **Canonical JSON:** UTF-8, keys sorted lexicographically, separators `,`/`:` without whitespace, `ensure_ascii=false`. All record-internal digests are computed over canonical JSON unless stated otherwise.
- **Artifact digest:** SHA-256 over the artifact file's raw bytes as committed.
- **Git blob binding:** each file also carries its git blob SHA-1 (`sha1("blob " + len + "\0" + bytes)`), matchable against the repository object store without trusting the record.
- **Mandate digest:** SHA-256 over the canonical `mandate` object excluding its own `digest` field.
- **Event hash:** SHA-256 over the canonical event object excluding its own `event_hash`, including `prev_event_hash`. First event: `prev_event_hash: null`.
- **Trace root:** `event_hash` of the last event; `genesis_trace.event_count` must equal the number of events.
- **Adoption view digest:** SHA-256 over the exact bytes of the rendered adoption view (§3.12). The adoption signature binds this digest together with the artifact digest and the record digest.
- **Record digest:** SHA-256 over the canonical record excluding the `signature` block. The signature, when made, signs this digest together with the artifact digest, mandate digest, trace root, and adoption view digest.
- **Defence binding:** the appended defence object carries the record's `record_id` and `record_digest`. The record references the defence object by name only (`defence_ref`), so a later defence outcome can never rewrite the record it defends.

## 3. Field specifications

### 3.1 `mandate` — REQUIRED

| Field | Req | Meaning |
|---|---|---|
| `owner` | REQUIRED | The human who owns the work and will adopt the result. |
| `authorisation` | REQUIRED | What authorised the work: the owner's instruction/approval, with date and form (e.g. chat approval of an exact scope). Genesis records the authorisation; HEIMEL/permits are the machinery that can issue it (§4). |
| `goal` | REQUIRED | What the artifact was to achieve. |
| `constraints[]` | REQUIRED (may be empty only if truly none) | Hard boundaries: no real money, existing lines only, no new platform, no external contact… |
| `initiating_input` | REQUIRED (or digest + sealed original) | The human's actual instruction, verbatim where disclosure allows — not a polished rewrite. |
| `initiating_input_medium` | REQUIRED | `typed`, `dictated`, `issue`, `email`, `meeting_decision`, `other`. |
| `non_goals[]` | OPTIONAL, recommended | What the work explicitly must not do or claim. |
| `success_criteria[]` | OPTIONAL, recommended | How the owner would know it was good enough. |
| `audience_and_context` | REQUIRED | Where the artifact lives and who relies on it. |
| `responsibility_scope` | REQUIRED | Who answers for what. |
| `recorded_at` | REQUIRED | When this mandate object was written into the record. |
| `retrospective` | REQUIRED (bool) | `true` if reconstructed after the artifact was finished. |
| `digest` | REQUIRED | Per §2.1. |

### 3.2 `artifact` — REQUIRED

| Field | Req | Meaning |
|---|---|---|
| `type` | REQUIRED | `source_file`, `code_change`, `release`, `test_suite`, `other_code`. |
| `title` | REQUIRED | Human-readable name. |
| `repo` | REQUIRED | `{owner, name, url}`. |
| `commit` | REQUIRED | Full commit SHA at which this exact artifact version exists. |
| `commit_binding` | REQUIRED | How the commit was confirmed: `github_read`, `local_clone`, `signed_commit`… (claim class applies). |
| `pull_request` | OPTIONAL | `{number, url, merged, merge_commit, head_sha}`. |
| `files[]` | REQUIRED | Each: `{path, sha256, git_blob_sha1, size_bytes}`. |
| `dependencies[]` | REQUIRED | Runtime/build dependencies the artifact's behaviour depends on (language runtime, libraries), each with version where known. An empty list must be a true statement, not an omission. |

### 3.3 `genesis_trace` — REQUIRED

`{root_hash, event_count, events[]}`. Event fields follow the investigation §2.4: `seq`, `event_id`, `prev_event_hash`, `event_hash`, `occurred_at`, `actor_type`, `actor_id`, `event_type`, `summary`, `rationale`, `decision`, `consequence`, `input_refs[]`, `output_refs[]`, `visibility` — plus the profile requirements:

- **`consequence_weight`** — REQUIRED: `decisive`, `substantial`, or `minor`, judged by consequence in the artifact, never by event count.
- **`artifact_delta` / `no_artifact_effect`** — REQUIRED for `decisive` and `substantial` events, per §3.3.1: exactly one of the two.

Event types: `instruction`, `premise_change`, `correction`, `rejection`, `selection`, `question`, `evidence_check`, `external_input`, `draft_created`, `tool_run`, `human_edit`, `risk_downgrade`, `scope_cut`, `approval`, `adoption`, `post_submission_defence`.

**The "no" rule:** a trace showing only instructions and approvals is indistinguishable from a rubber stamp with good logging. A record at G1 or above MUST include every material `rejection`, `correction`, `premise_change`, and `risk_downgrade` known to the assembler, or state explicitly that none occurred. Rejected alternatives are first-class content: they are where the steering hand is most visible, and where a fabricated trace is most expensive to keep consistent.

#### 3.3.1 `artifact_delta` is normative (0.2)

In 0.1, `artifact_delta` was free text, required only for `decisive` events. That left the central claim of a steering event — *this decision changed the code* — as narrative. The investigation's ENTP table (§3.1) already stated the limit: that rejections and corrections *affected the artifact* is supported only partially, and only with "diff- eller konsekvensbinding mellom hendelse og artefaktversjoner". 0.2 makes that binding mandatory.

**Rule (normative).** For every event with `consequence_weight` `decisive` or `substantial`:

- **If the event claims to have affected code**, it MUST carry a structured `artifact_delta`:

```json
"artifact_delta": {
  "kind": "code_change | merge | test_change | other",
  "before": {"ref": "…", "digest": "sha256:… | null", "description": "…"},
  "after":  {"ref": "…", "digest": "sha256:… | null", "description": "…"},
  "diff_ref": "a resolvable reference to the diff, or to the document that records it",
  "reconstruction_basis": "git_history | contemporaneous_documents | documentary_record",
  "description": "optional free text, carried over from 0.1 where it existed"
}
```

The shape is the causal chain in miniature: **decision event → before state → causal delta → after state** — not `decision event → narrative description`. `before`/`after` SHOULD carry digests wherever a digest exists; a `null` digest is permitted only where the state was never committed (e.g. a relayed proposal's behaviour) and the `description` says what the state was. `reconstruction_basis` states honestly how the pair was established: `git_history` (both states are commits/objects in the repository), `contemporaneous_documents` (states documented while the work happened), or `documentary_record` (states reconstructed from the documents of the work — design, reports, proposal packages — because intermediate code states were never individually committed).

- **If the event did not affect code**, it MUST be explicitly marked instead:

```json
"no_artifact_effect": true,
"no_artifact_effect_reason": "why this event changed no code state"
```

Authorisations, external inputs, provenance clarifications, test runs and measurements are typical honest cases: they steer or evidence the work without themselves changing code. Marking them is not a downgrade; it is what keeps the delta-bearing events meaningful.

- An event MUST NOT carry both a delta and the marker, and a `decisive`/`substantial` event MUST NOT carry neither. The checker rejects all three violations. `minor` events may carry either, neither, or a delta under the same shape rules.

### 3.4 `verification` — REQUIRED

| Field | Req | Meaning |
|---|---|---|
| `tests[]` | REQUIRED if tests exist | Each: `{name, path, framework, command, result{total, passed, failed}, run_context}`. `command` must be runnable at the bound commit. |
| `rerun_instructions` | REQUIRED if tests exist | Exact reproduction steps for a receiver. |
| `ci[]` | OPTIONAL | CI runs bound to the commit, with links/status. |
| `adversarial_tests[]` | OPTIONAL | Tests designed to break the artifact's own claims (replay, mutation, self-report, bypass), with results. |
| `signed_receipts[]` | OPTIONAL | Receipts issued by systems in the chain (settlement receipts, transparency-log entries), each verifiable against its issuer. |
| `independent_verification[]` | OPTIONAL | Checks by a process other than the producer: `{verifier, what, result, ref}`. A re-read of merged content from the canonical repo is a binding check, not an independent re-implementation — and must be described as such. |
| `known_limits[]` | REQUIRED | What this verification does **not** establish. |

The *strength* of what this block establishes is graded separately, as `artifact_verification` (V-scale, §3.10) — never merged into the trace's G-level.

### 3.5 `effect` — REQUIRED

| Field | Req | Meaning |
|---|---|---|
| `baseline` | REQUIRED if any effect is claimed | The comparison state, reconstructible by a receiver. |
| `result` | REQUIRED if any effect is claimed | The measured outcome under the same conditions as the baseline. |
| `measurements[]` | OPTIONAL | Each: `{name, method, value, baseline_value, evidence_class}` with `evidence_class` in `measured`, `simulated_fixture`, `claimed`. Scripted-scenario numbers are `simulated_fixture`, never `measured`. |
| `simulation` | OPTIONAL | `{present, description}` — simulations are evidence about mechanism behaviour, not about the world. |
| `monte_carlo` | REQUIRED as a statement | `{present: bool, …}` — if absent, say so; silence is not an answer. |

### 3.6 `provenance` — REQUIRED

`contributors[]`, each: `{kind: human | model | tool | external_source, name, role, contribution, assertion_class}` where `assertion_class` is `signed_by_tool`, `gathered_log`, or `subject_declared` (the investigation §2.5 discipline: a model's statement about itself is `subject_declared` at best). External sources that materially shaped the artifact — including other agents' proposals — belong here, named as what they were.

### 3.7 `value` — REQUIRED

| Field | Req | Meaning |
|---|---|---|
| `documented_effect` | REQUIRED | The effect/value the artifact has **demonstrably** produced, stated at the strength the evidence carries. |
| `not_produced[]` | REQUIRED | What it has not produced (no deployment, no qualified capacity, no revenue…). |
| `evidence_refs[]` | OPTIONAL | Reports/receipts carrying the outcome evidence. |

Claimed value does not belong in this field. If it is not documented, it is not value yet.

### 3.8 `signature` — REQUIRED object; signature may be pending

| Field | Req | Meaning |
|---|---|---|
| `status` | REQUIRED | `SIGNED` or `UNSIGNED_DRAFT`. An unsigned record is a **draft** and must be labelled as such wherever shown. |
| `record_digest` | REQUIRED | SHA-256 per §2.1, computed over the record excluding this block. |
| `adoption` | REQUIRED | `{statement_version: "adoption/0.2", statement, artifact_digest, view_ref, view_digest, identity_binding, adopted_at, signature}`. The statement (investigation §2.6): the adopter has reviewed this exact version, adopts it as their contribution, takes responsibility for its content, used the contributors listed in `provenance`, and will explain and defend the material choices or accept the contribution being treated as insufficiently supported. It must **not** claim "I wrote every line" when untrue. `signature: null` while unsigned. |
| `adoption.view_ref` / `adoption.view_digest` | REQUIRED (0.2) | The deterministic adoption view (§3.12) and its SHA-256. The signature binds the view digest together with the artifact digest: the human signs *what they actually saw*, not a JSON they never read. |
| `adoption.identity_binding` | REQUIRED (0.2) | `{type, ref, identity_assurance}` with `type` in `github`, `domain`, `institution`, `self_signed`. Per decision D2 (§8): a GitHub-, domain- or institution-bound key is used where available; a self-signed key is permitted with `identity_assurance: "self_asserted"`, explicitly weaker. There is **no central REHT identity** and no identity registry. |
| `evidence_object_digests` | OPTIONAL | Digests of the principal evidence objects the signature also covers (test files, reports). |
| `signing_instructions` | REQUIRED while unsigned | Exactly what the owner must review and sign, and how. **No one may sign on the owner's behalf.** |

**The `adoption.signature` object is method-typed.** Exactly two methods are defined:

| `method` | Object shape | What the checker establishes |
|---|---|---|
| `email` | `{method, evidence: {from, message_id, body_digest, …}, adopted_record_digest, adopted_view_digest, adopted_artifact_digest}` | Structural completeness of the account-bound email evidence (sender, message id, body digest and the three adopted digests present and syntactically valid, with the adopted artifact digest equal to the current artifact). The historical record/view digest claims may refer to the unsigned draft; their transition and account origin are not authenticated by this completeness check. Evidence of an account-sent adoption — **not** a cryptographic signature, and the checker claims nothing more. |
| `ed25519` | `{method, key_id, public_key, value}` — `public_key` is base64 of the 32 raw public-key bytes, `value` is base64 of the 64-byte signature, `key_id` names the key | Cryptographic verification of `value` against `public_key` over the adoption signing bytes: the domain prefix `REHT-GENESIS-ADOPTION-V1` and the canonical encoding of `{record_id, record_digest, view_digest, artifact_digest, statement, identity_binding, adopted_at, key_id}` — the record's own `record_id`, `signature.record_digest`, `adoption.view_digest`, `adoption.artifact_digest`, the adoption statement itself, the identity binding, the adoption time and the key id. This is the same binding the World Commander adoption gate uses in WC #246 (`adoption_signing_bytes`): the statement and the identity binding are inside the signed bytes, so changing either without re-signing fails verification. |

**Evidence levels are distinct, and are reported distinctly.** An `ed25519` adoption in this profile carries a **self-asserted key**: the public key travels in the record itself (decision D2), and verification against it establishes that the holder of the corresponding private key signed this exact adoption claim (identity binding and statement included). It establishes nothing about an external trust anchor. A **pinned identity** is a different, stronger evidence level: the key is held in an operator-pinned trust map outside the record, and the identity binding must match the pin (the WC #246 route). This checker implements the self-asserted level only, and never reports it as pinned. The `email` method sits at neither level: its structural completeness check is evidence bookkeeping, and is never reported as cryptographic authentication.

A `SIGNED` record whose signature object is not a structured object with a method, names an unknown method, lacks its key or value, or fails verification is reported by the checker as **"signature authenticity NOT VERIFIED"**: per §3.9 a receiver must treat such a record as unsigned. Presence of a non-empty signature field is never verification. An `ed25519` check that cannot run (the verifying library unavailable to the checker) likewise fails closed as NOT VERIFIED, never as a pass.

### 3.9 `limitations` — REQUIRED, verbatim, status-dependent

Every record MUST carry the investigation's fixed limitation line, verbatim, in both languages — in the variant that matches the record's signature status. The line speaks of "a signed adoption"; on a record whose adoption has not happened, that sentence is false, and a format that exists to eliminate semantic leakage may not leak in its own limitation line. There are therefore exactly two variants, selected by `signature.status`:

**Signed variant** — REQUIRED when `signature.status` is `SIGNED` (and permitted only then; the checker additionally requires the adoption signature and `adopted_at` to be present on a SIGNED record, and a receiver must treat a record whose signature does not verify against the bound identity as unsigned, carrying the draft variant):

> **EN:** "This record verifies the integrity of a disclosed steering trace and a signed adoption of the identified artifact. It does not by itself verify depth of thought, factual correctness, or comprehension. Comprehension may be tested through the linked defence process."

> **NO:** "Denne posten verifiserer integriteten til et fremlagt styringsspor og en signert adopsjon av det identifiserte artefaktet. Den verifiserer ikke alene tankedybde, faktisk korrekthet eller forståelse. Forståelse kan prøves gjennom den tilknyttede forsvarsprosessen."

**Draft variant** — REQUIRED when `signature.status` is `UNSIGNED_DRAFT`:

> **EN:** "This record verifies the integrity of a disclosed steering trace of the identified artifact. The record is an unsigned draft: no adoption of the artifact has taken place, and none is claimed. It does not by itself verify depth of thought, factual correctness, or comprehension. Comprehension may be tested through the linked defence process."

> **NO:** "Denne posten verifiserer integriteten til et fremlagt styringsspor for det identifiserte artefaktet. Posten er et usignert utkast: ingen adopsjon av artefaktet har funnet sted, og ingen adopsjon påstås. Den verifiserer ikke alene tankedybde, faktisk korrekthet eller forståelse. Forståelse kan prøves gjennom den tilknyttede forsvarsprosessen."

The checker (§6) **requires** the variant matching the record's status: the signed variant on an `UNSIGNED_DRAFT` record is a rejection, as is the draft variant on a `SIGNED` record. When a draft is signed, the limitation lines are replaced by the signed variant as part of the signing act, before the record digest is recomputed and signed.

Plus `not_proven[]`: the record-specific list of what this record does not prove (from the ENTP table, investigation §3.1).

### 3.10 Three separate dimensions — never blended (0.2)

0.1 reported assurance as one level plus a modifier, and placed "the owner available for direct defence" inside G4. That blended two different properties into the trace level, against the design's own ENTP principle. 0.2 separates them into **three dimensions, always reported separately, never merged into one score**:

#### Dimension 1 — `trace_assurance`: G0–G4

How the steering trace came to be and how it is anchored. Levels describe **anchoring and contemporaneity of the trace**, never depth of judgment.

| Level | Combination |
|---|---|
| **G0** | Signed adoption + provenance declaration, no trace. |
| **G1** | Trace assembled **after** the artifact was finished (`retrospective: true`), even if individual sources are genuine and checkable. Must be labelled retrospective. |
| **G2** | Trace hash-linked **while work was in progress**, no independent time anchoring. |
| **G3** | G2 + trace batches/roots timestamped or logged externally **during** the work. |
| **G4** | G3 + critical events bound to independent artifacts (commits, test runs, received mail, third-party results) **at the time they occur**. *(0.2: defence is no longer part of G4 — see dimension 3.)* |

> **ENTP, stated explicitly:** no trace_assurance level — **including G4** — is evidence of understanding, depth of thought, or correctness. A G-level says how the trace was anchored, nothing more. Any reading of a G-level as an understanding verdict is a category error this format exists to prevent.

#### Dimension 2 — `artifact_verification`: V0–V4

How strongly the artifact's own claims (tests, receipts, effect) are verified. Grounded in the verification bindings of §3.4 and the 0.1 `verification_strength` modifier, which 0.2 supersedes:

| Level | Meaning | 0.1 correspondence |
|---|---|---|
| **V0** | **None.** No verification bound to the artifact: no tests/receipts referenced, or references not bound to the artifact digest/commit. | `unbound` |
| **V1** | **Claimed.** Verification results asserted by the producer and bound to the exact artifact digest/commit, but not re-run or checked by any other process. | `bound_only` |
| **V2** | **Bound and re-run.** Bound to the exact artifact and actually re-run, with matching results, by a process other than the original run. | `bound_and_rerun` |
| **V3** | **Independent verifier.** Verification performed by a verifier independent of the producer — its own checks against the bound artifact (an independent verifier service/CLI, a receiver's own verification run), beyond re-running the producer's suite. | — (the 0.1 `independent_verification[]` entries count toward V3 only when the verifier applied its own checks; binding reads alone do not) |
| **V4** | **Independent replication.** The claimed effect independently reproduced from the record's pointers by an independent party: baseline reconstructed, effect re-derived, open to contradiction. | — |

Effect measurements labelled `simulated_fixture` never raise any V-level: they evidence mechanism behaviour on scripted inputs, at V-strength for the *mechanism claim only*, and say nothing about the world.

#### Dimension 3 — `defence`: a separate appended object

`defence` is **not a field of the record and never part of trace assurance**. It is a separate evidence object (`genesis-defence/0.2`), appended after the record, binding to it by `record_id` + `record_digest`:

```json
{
  "object_version": "genesis-defence/0.2",
  "record_id": "…",
  "record_digest": "…",
  "artifact_digest": "…",
  "status": "NOT_REQUESTED | AVAILABLE | PASSED | FAILED",
  "requested_by": null, "requested_at": null,
  "questions": [], "responses": [], "outcome_recorded_at": null
}
```

Defence is part of the protocol (decision D4) because it is the only channel that addresses understanding at all: the adopter answers concrete questions about the record's material choices (the investigation §4.3 discipline — short, concrete, about choices and consequences, never rhetorical performance). Its outcome is recorded in the defence object alone. A `PASSED` defence raises **no** G- or V-level; a `FAILED` or refused defence lowers **none** either — it simply stands as its own evidence for the receiver's own decision. The record references the object by name (`defence_ref`) so the original record is never rewritten by its defence.

### 3.11 `observation_coverage` — REQUIRED (0.2)

The investigation is explicit that completeness of a trace can never be proven absolutely (its §3.3, attack 5: selective omission). What *can* be stated is what the producer actually observed. 0.2 therefore requires:

| Field | Req | Meaning |
|---|---|---|
| `capture_sources[]` | REQUIRED | Each: `{source, kind, assertion_class}` — the channels the trace was actually captured from (conversation record, contemporaneous documents, repository record, process logs…). |
| `coverage_start` / `coverage_end` | REQUIRED | The window the capture covers. |
| `source_continuity` | REQUIRED | How continuous the capture was, stated honestly: contemporaneous capture, or retrospective reconstruction from named persistent sources. |
| `known_unobserved_channels[]` | REQUIRED | Channels known *not* to be captured (internal reasoning of a delegated builder, a proposal author's internal process, side channels). May be empty only if truly none are known. |

The block states what was observed; it never claims the story is whole. The difference between "this is the whole history" and "these sources were captured over this window, and these channels were not" is the difference between a claim that cannot be supported and one that can.

### 3.12 `adoption_view` — REQUIRED for adoption (0.2)

A signature over a JSON record is a signature over something the signer never actually read in that form. 0.2 therefore defines the **adoption view**: a deterministic rendering of the record, and the exact view the human approves. The adoption signature binds the digest **of that view** together with the artifact digest (§3.8).

The view contains, in this fixed order: **mandate** (owner, authorisation, goal, constraints) · **artifact** (title, repo, commit, files with digests) · **decisive choices** (all `decisive` events, in trace order) · **most important rejections** (all `rejection` events, in trace order) · **verification** (tests with results and commands; the V-level and G-level with their one-line bases) · **limitations** (the verbatim limitation line, both languages, in the status variant of §3.9, and the record's `not_proven` list) · **contributors** (kind, name, role from `provenance`). Contributor roles state what the contributor has actually done; an adoption that has not happened is recorded as pending, never as done (see §9, leak fix 1).

Determinism is normative: fixed section order and headings, record order for lists, trace order for events, no timestamps, no locale-dependent formatting, and no signature-block content (the view must not depend on the signature that binds it). The reference renderer is `render_adoption_view.py`, delivered with this profile; the checker verifies that the view file's SHA-256 equals `signature.adoption.view_digest`.

### 3.13 `highlights` — REQUIRED, rule-chosen (0.2)

A receiver reads the highlighted events first; if the sender chooses them, the highlights are advertising. Per decision D3, highlights are **chosen by rule, not by the sender**:

- **(a) most important correction or premise change** — the `correction`/`premise_change` event with the highest `consequence_weight`; ties broken by earliest `seq`;
- **(b) largest rejection** — the `rejection` event with the highest `consequence_weight`; ties broken by earliest `seq`;
- **(c) last material decision** — the last event (highest `seq`) with `consequence_weight` `decisive` or `substantial` and a non-null `decision`.

The record carries `highlights` with the rule named (`genesis-highlights/0.2`) and the three selected `event_id`s. The checker **recomputes the selection from the events and rejects the record if the stated highlights differ** — a sender cannot quietly substitute a flossier rejection for the largest one.

### 3.14 `challenge` — REQUIRED (0.2)

Per decision D5: a receiver may challenge **specific events**, identified by `event_id`, and a concrete dispute must identify the claim in the event that is challenged. A challenge may request opening of that event's sealed material (events carry `visibility`, including `sealed` and `challenge_only`) or a direct defence of the challenged claim. There is **no general right to the full process log**: the trace is disclosed under the record's terms, not on demand. The record carries `challenge: {scope: "specific_events_only", full_log_disclosure: false, terms}` stating this.

## 4. Composition with the existing stack

Genesis **relates to** the existing components; it does not depend on any of them, and none of them is replaced by it.

| Component | Relation |
|---|---|
| **HEIMEL / Permits** | Supply **mandate and authority**: the `mandate.authorisation` in a Genesis record can reference a HEIMEL permit bound to the exact effect. Genesis records that the authorisation existed and what it covered; HEIMEL is the machinery that issues and enforces it. |
| **Evidence Contract / Fact Ladder** | Supply **evidence strength**: the claim classes and ladder rungs that `verification`, `effect`, and `provenance` entries are labelled with. Genesis binds the chain; the ladder grades each link. |
| **Waiting Room** | Prevents **"done" without verification**: an artifact sits in the Waiting Room until its verification bindings check out. A Genesis record for an artifact still in the Waiting Room must say so in `verification.known_limits`. |
| **Economic Instrument (TraXin)** | Can **price and settle on verified effect**: where an artifact's `effect` is verified, the instrument is the existing machinery that can turn it into reservation, settlement, and distribution. Genesis is the index that makes the effect findable and checkable; it moves no money itself. |
| **Genesis** | **The index binding the chain to the artifact**: mandate → trace → verification → effect → value, under one digest and one adoption. |

**Code is the reference implementation** because it has the richest, most reproducible evidence: commits either exist or they don't, tests either re-run green or they don't, baselines either reconstruct or they don't. The WIMSE/mailing-list profile and the scholarly-work profile are later profiles of this same primitive, with weaker native evidence and correspondingly stronger reliance on contemporaneous anchoring and direct defence.

## 5. Landscape and positioning: a semantic layer, not a new crypto stack

**Architectural direction (njål, 2026-12-19): do NOT build a new cryptographic provenance stack.** Genesis is a **semantic layer over existing standards**. The ownable artifact is the **Genesis predicate**: an open attestation type for *mandate + decision trace + artifact + verification + effect*, compatible with in-toto / SCITT. The reference stack:

```text
Git / OmniBOR            artifact & dependency identity
  → in-toto / SLSA       attestations, build + source provenance
  → Sigstore             signing
  → SCITT / Rekor        transparency
  → Genesis predicate    mandate, decisions, verification, effect
  → test / verifier / effect receipts
```

None of the layers below Genesis answers the differentiator question. Genesis exists to ask it in one bound place:

> **«Hvorfor eksisterer denne endringen, hvem hadde mandat til å frembringe den, hvilke alternativer ble forkastet, hvilken eksakt kode ble resultatet, hvem eller hva verifiserte påstandene, og hvilken målbar virkning fulgte?»**

Positioning against the landscape (vendor/project claims below are as relayed in njål's research feed, 2026-12-19; they are leads to cite carefully, not independently verified by REHT):

| System | What it does | The gap Genesis fills |
|---|---|---|
| **SLSA / OpenSSF** | Build + source provenance levels. | No mandate, no rejected choices, no steering, no effect. |
| **in-toto + Sigstore / Rekor** | Generic attestation format + signing + append-only transparency log. | Solves tamper-evidence; not *why*, and not proof-of-effect. |
| **GitHub Artifact Attestations** | Binds an artifact to workflow/repo/commit. | Explicitly provenance/integrity only — one layer below Genesis. |
| **IETF SCITT** (RFC 9943, Proposed Standard June 2026 per the relayed analysis) | Transparent signed statements about supply-chain artifacts. | Candidate transport/transparency layer for Genesis statements; does not define Genesis semantics. |
| **OmniBOR / GitBOM** | Content-addressed input→output dependency identity. | Provenance/time/license explicitly out of its scope; candidate artifact backbone. |
| **GUAC / Grafeas** | Lifecycle metadata aggregation; Grafeas models source→build→test→analyse→deploy→monitor. | Close to a data model for the Genesis index, without mandate/genesis logic or value. |
| **Tekton Chains** | Observes actual pipeline runs and signs attestations. | Close to contemporaneous capture; CI/CD scope only. |
| **Velasco et al. 2026, "Automated and Explainable Provenance of AI-Generated Code"** | Closest research neighbour: traces generated code to prompt components / training data / model internals. | AI-output explanation and compliance — not mandate → choices → verification → effect. |

### 5.1 The Genesis predicate

The worked record is expressed **also** as an in-toto-style statement, alongside the standalone JSON:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [{ "name": "src/traxin/compute_exchange.py",
                "digest": { "sha256": "<artifact sha256>", "gitblob": "<git blob sha1>" } }],
  "predicateType": "https://reht.dev/attestations/genesis/v0",
  "predicate": { "…": "the Genesis record (canonical fields of §2–§3)" }
}
```

The subject digest is the artifact digest; the predicate is the Genesis record itself. **SCITT / Rekor is the intended transparency route** for such statements — statements about the record can later be registered as transparent signed statements — **but no SCITT or Rekor integration exists yet, and none is claimed.** The predicate semantics, the standalone record, the in-toto expression, the adoption-view renderer and the checker are what exists. Signing (Sigstore or a local key) enters only when njål signs the adoption; the stack below the predicate is deliberately reused, not rebuilt.

## 6. Checker

`verify_genesis.py` (stdlib only, delivered with this profile) validates a record against this spec:

- required-field completeness for the canonical fields in §2–§3, including the 0.2 blocks (`observation_coverage`, `highlights`, `challenge`, `defence_ref`);
- canonicalisation and digest recomputation: mandate digest, record digest, every event hash, trace root, event count;
- **the 0.2 delta rule (§3.3.1):** every `decisive`/`substantial` event carries a structured `artifact_delta` or an explicit `no_artifact_effect` marker with a reason — both or neither is a rejection;
- **highlights recomputed** by the locked rule (§3.13) and compared with the record's stated selection;
- **dimension separation (§3.10):** `trace_assurance` in G0–G4, `artifact_verification` in V0–V4, no 0.1 leftover keys, and no `defence` key inside `assurance`;
- artifact digest and git blob SHA-1 recomputation when given the artifact file (`--artifact`);
- commit existence when given a local clone (`--repo`, via `git cat-file`) — otherwise reported as NOT CHECKED, never silently passed;
- presence of the limitation line, verbatim, both languages, in the variant matching the record's signature status (§3.9) — the draft variant is required on an `UNSIGNED_DRAFT` record and the signed variant on a `SIGNED` record; the wrong variant is a rejection;
- signature/adoption status and digest equality, including the **adoption view digest** when given the rendered view (`--adoption-view`);
- the **defence object** when given (`--defence`): `genesis-defence/0.2`, matching `record_id` and `record_digest`, status in the enum;
- when given the in-toto expression (`--intoto`): the wrapper's `_type` and `predicateType`, that the predicate is this record, and that **the wrapper's subject digest matches the artifact digest in the Genesis payload**;
- prints the three-dimension status (trace_assurance / artifact_verification / defence) and the explicit **NOT PROVEN** list.

Exit code 0 means "internally consistent and complete per spec" — **not** "true". The checker verifies a representation's integrity, exactly as the limitation line says.

## 7. What Genesis refuses to be

Not authorship, not copyright, not AI detection. No humanity score, no biometrics/keystroke/screen recording, no global identity registry, no central REHT identity, no automatic acceptance or moderation, no token/market mechanism, no reputation scoring, no legal-authorship verdict. Scope was explicitly **not** expanded in 0.2: no market mechanisms, no reputation, no AI detection were added, and none may be smuggled in as "extensions" of this profile. A Genesis record is evidence for a human decision, not a replacement for one.

## 8. Decision log — the five open questions, closed (njål, 2026-12-19 15:44 CET)

The investigation (§7) left five open questions. Njål closed all five; the decisions govern this profile:

| # | Question | Decision (locked) |
|---|---|---|
| **D1** | Which profile first — mailing lists or written/code work? | **Code first.** The code profile is the reference implementation (already the v0 scope decision); other profiles derive from it. |
| **D2** | How strong must identity binding be? | **GitHub-/domain-/institution-bound key where available; self-signed permitted with explicitly weaker identity assurance** (`identity_assurance: "self_asserted"`). **No central REHT identity.** |
| **D3** | Who chooses the highlighted events? | **The rule chooses** (§3.13): most important correction/premise change + largest rejection + last material decision. Never sender-chosen. |
| **D4** | Is direct defence part of the format or practice around it? | **Part of the protocol, but a separate appended evidence object** (§3.10, dimension 3). Never part of trace assurance. |
| **D5** | Who may demand opening of sealed events, and at what threshold? | **The receiver may challenge specific events only; no general right to the full process log.** A concrete dispute must identify the claim challenged (§3.14). |

Direction lock, same decision: *«Genesis binder beslutningsårsaken til det etterprøvbare resultatet»* — Mandat → styringsvalg → konsekvens → artefakt → verifikasjon → effekt → adopsjon. Genesis's distinguishing property is representing **the steering causality** and making it falsifiable; SLSA, C2PA, SCITT, Sigstore and the rest can supply components underneath the chain.

## 9. Version history

**`genesis-record/0.1` → `genesis-record/0.2`** (2026-12-19). Changes, all from njål's locked 0.2 direction:

1. **`artifact_delta` normative and structured** for `decisive`/`substantial` events (§3.3.1): before state → causal delta → after state, or an explicit `no_artifact_effect` marker with reason. In 0.1 it was free text, required only for `decisive`.
2. **Three separate dimensions** (§3.10): `trace_assurance` (G0–G4), `artifact_verification` (V0–V4, superseding the 0.1 `verification_strength` modifier), and `defence` as a separate appended object. Defence removed from G4. Explicit ENTP statement: no G-level is evidence of understanding.
3. **`observation_coverage`** block (§3.11): what the producer actually observed — never a completeness claim.
4. **`adoption_view`** (§3.12): deterministic rendered view; the adoption signature binds the view's digest plus the artifact digest. Adoption statement version `adoption/0.2`; `identity_binding` added (D2).
5. **Five open questions closed** and recorded (§8): code first (D1); identity binding (D2); **rule-chosen highlights** (§3.13, D3); defence as separate object (D4); **specific-event challenge terms** (§3.14, D5).
6. **Direction statement locked** (title block): Genesis binds the decision cause to the checkable result; scope explicitly not expanded — no market mechanisms, no reputation, no AI detection.

**`genesis-record/0.2` — semantic-leak fixes** (2026-12-19, njål 16:07 CET; no new fields, no version bump — the record format is unchanged, two of its values and one checker rule are corrected):

1. **Contributor roles must not claim an adoption that has not happened.** The worked record's adoption view listed the owner's role as including "adoption" while the record was `UNSIGNED_DRAFT`. Corrected to "mandate, scope, corrections, merge approval; adoption pending". The rule is general (§3.12): a role states what the contributor has actually done; a pending act is recorded as pending.
2. **The limitation line is status-dependent** (§3.9). The fixed line speaks of "a signed adoption"; carried on an unsigned draft it was technically false — the exact class of semantic leakage Genesis exists to eliminate. The spec now defines a signed variant and a draft variant, and the checker requires the variant matching `signature.status` (a signed-variant line on an unsigned record fails, verified by negative test).

---

*Profile author: Framleis (Muse), under njål's mandate; core framing locked by njål 2026-12-19 15:31 CET; landscape/semantic-layer direction set by njål 2026-12-19 15:33 CET; 0.2 direction and decision log locked by njål 2026-12-19 15:44 CET. The worked example (`genesis-compute-exchange.json`, also expressed as `genesis-compute-exchange.intoto.json`, with `genesis-compute-exchange.adoption-view.md` and `genesis-compute-exchange.defence.json`) is a G1 / V2 retrospective draft, defence NOT_REQUESTED, awaiting njål's own signature.*
