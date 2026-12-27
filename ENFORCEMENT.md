# Genesis — Enforcement at the Tool Boundary

> «Et verifiserbart artefakt som kan etterprøves, beviser ikke noe annet enn ærlighet — og det er nettopp det som må bevises.»
>
> *A verifiable artifact that can be re-examined proves nothing other than honesty — and that is exactly what must be proved.*

Surface 1 put Genesis *inside the working session* as five tools an
agent can call. That is not enough. A tool the agent *can* call is a
tool the agent can forget, skip, or call only for the parts of the
work that look good — and a record assembled that way evidences a
curated history, consistently. The trace is only worth what its
completeness is worth, and completeness cannot rest on the producer's
diligence.

So Genesis moves one layer down: **into the execution loop, at the
tool boundary, as a gate — not into the agent's prompt, as a
request.**

> **Provenance is enforced at the tool boundary, never requested in
> the prompt.**

This is the Genesis analogue of authorisation at commit time. A
system prompt that says "please keep a provenance record" is an
instruction to the very party whose honesty the record is supposed
to evidence; it binds nothing. A wrapper around the tool surface
binds everything that passes through it, identically, regardless of
which model, harness or operator is on the other side — Codex,
Claude, Gemini, OpenBot, World Commander, or a human driving the
same tools by hand. The prompt may still *ask*. The gate does not
care whether it asked.

## The loop

Enforcement wraps the working session in the six-step Genesis loop:

1. **`genesis_capture` before the first action.** A record is opened
   before any mutating work begins, locking the need, the mandate,
   the base state (for code: the base commit) and the expected
   result. The mandate is digest-locked at capture; nothing about
   what the work was supposed to be can be rewritten afterwards to
   fit what it became.
2. **`genesis_decide` at every steering moment.** When the agent
   chooses a solution, discards an alternative, or changes course,
   the decision is appended to the record's hash-chained trace
   *while the work happens* — the choice, the rejected alternative,
   the reason. This remains the agent's explicit call: steering is
   the one thing the wrapper cannot observe on its own, and the
   record does not pretend otherwise.
3. **Tool outcomes bind automatically.** Every mutating tool call
   that passes the wrapper — its name, a digest of the exact call,
   its success or failure, and a digest of its effect — is appended
   to the active record's trace by the wrapper itself. The agent
   does not have to remember, and cannot choose to forget. Outcome
   bodies are never copied into the trace; the trace carries
   digests, so the binding is checkable without disclosing content.
4. **`genesis_verify` against the actual artifacts.** Before a
   result may leave the session, the record is checked — by the
   canonical checker, run as a separate process over the stored
   record, its adoption view and its defence object. The stronger
   form is a verifier the producer does not control at all; the
   wrapper's requirement is that verification is a *separate act
   over the artifacts*, never the producing agent's own claim that
   it checked.
5. **`genesis_adopt` is the only way onward.** A result is released
   only when verification passes **and** the adoption payload is
   signed — an identified hand, over the exact digests of the
   record, the adoption view and the artifact. No payload, no
   release; a digest mismatch signs nothing and releases nothing.
6. **`genesis_view` is how the next agent resumes.** The
   deterministic adoption view is the handover: the next agent — or
   the same agent after a restart, or a different harness entirely —
   reads the record and continues from the verified trace instead
   of reconstructing history from memory, logs, or the previous
   agent's summary of itself.

## The two gates

The wrapper classifies every tool call and applies exactly two
gates:

> **Gate 1 — no active record → no mutating action.**
> A mutating tool call is refused unless a Genesis record is active
> for the session's mandate context. The refusal is structured: it
> names the gate, the tool, its class, and what is missing
> (`genesis_capture` first). Read-only tools are never gated:
> looking is not acting, and a gate that blocks inspection only
> teaches callers to route around it.

> **Gate 2 — no verified, signed payload → no merge, deploy or
> adoption.**
> A release-class tool call is refused unless the active record
> verifies (checker PASS) **and** carries a signed adoption. The
> refusal is structured and fail-closed, exactly like
> `genesis_adopt`'s own behaviour. Once a release passes, the
> record is closed: its trace is signed and sealed, and further
> mutation requires a fresh capture. A signed record is a finished
> statement, not a working buffer.

## Tool classification

Every tool a gateway serves is classified explicitly, in a reviewed
table in code — not inferred from names, descriptions or hints
supplied by the tool itself:

| Class | Meaning | Gate |
|---|---|---|
| **read-only** | Observes state; changes nothing outside the call. | Never gated. |
| **mutating** | Changes state inside the governed workspace: writes, executions, registrations, process control. | Gate 1; outcome bound to the trace automatically. |
| **release-class** | Carries a result out of the governed workspace, or changes what production serves: merge, deploy, service-state changes, settlement release, adoption. | Gate 2. |

**Unclassified tools default to mutating.** A tool nobody has
classified is treated as state-changing until a reviewer decides
otherwise — fail-closed, so a newly added tool can never silently
become an ungated side channel. The Genesis tools themselves are
the governance machinery and are classified by their effect on the
record: `genesis_verify` and `genesis_view` are read-only;
`genesis_capture` is the act that satisfies Gate 1;
`genesis_decide` appends steering to the record it names;
`genesis_adopt` is release-class and is itself the Gate 2 mechanism
for adoption, with its own fail-closed logic unchanged.

## The context model

A gate needs to know *which* record a call belongs to. The wrapper
binds calls to the record active in the caller's session/mandate
context: `genesis_capture` opens a record and makes it the active
one; `genesis_view` on an existing record makes that record active
(the resume step of the loop). A gateway serving several concurrent
sessions keeps one active record per session context. There is no
ambient, context-free mutation: if no record is active in the
context a mutating call arrives in, Gate 1 refuses it. Internal
callers of the same gateway — schedulers, dispatchers, other
profiles — pass through the same wrapper. A side channel around
the tool boundary is a hole in the gate, whatever its intentions.

## Portability

Nothing in this design is specific to one server. The contract is:

- a **tool surface** whose calls pass through a gateway or wrapper
  the caller does not control;
- a **classification table** for that surface, defaulting to
  mutating;
- the **two gates**, applied at the boundary;
- **records** in the canonical genesis-record format, checked by
  the canonical checker.

Any harness that routes its tool calls through such a gateway can
implement the same wrapper and produce records that pass the same
checker. The World Commander owner MCP gateway is the **reference
implementation**: the classification table, gate logic and staging
tests ship with it (behind an operator flag, default off — merging
the wrapper changes no behaviour until the operator activates it,
and activation is a separate, deliberate act).

## Honest limits

- **The gate binds what passes through it.** Work done entirely
  outside the wrapped tool surface leaves no trace events, and the
  record will verify — consistently, over an incomplete history.
  Enforcement raises the cost of an unrecorded channel from
  "forgetting" to "deliberately routing around the gateway"; it
  does not make side channels impossible. Coverage is a property
  of the deployment, and a record's `observation_coverage` must
  keep saying so.
- **Automatic outcome binding is observation, not steering.** The
  wrapper's trace events evidence that a call happened and what
  its digest-bound effect was. Why the agent chose it remains the
  agent's `genesis_decide` — or its absence, which the trace then
  also shows.
- **No gate level is evidence of understanding.** Enforcement makes
  the trace harder to fake and impossible to skip by accident. It
  still evidences traceable steering and a signed adoption — never
  depth of thought, factual correctness, or comprehension. That
  line is fixed, in every record, and no wrapper changes it.

---

*Enforcement specification, 2026-12-20. Companion to the expansion
plan (EXPANSION.md). Reference implementation: the Genesis
enforcement wrapper in the World Commander owner MCP gateway
(`wc_genesis_enforce.py`), built behind `WC_GENESIS_ENFORCE`,
default off, activation a separate operator decision.*
