# Genesis — Expansion Plan

> «Et verifiserbart artefakt beviser ikke ærlighet. Det gjør det utleverte arbeidet etterprøvbart, med sine begrensninger synlige, og det er nettopp det som kan kreves og kontrolleres.»
>
> *A verifiable artifact does not prove honesty. It makes the disclosed work independently checkable, with its limitations visible, and that is exactly what can be demanded and verified.*

A Genesis record makes the disclosed work independently checkable. It does not prove that the disclosure is complete, that the contributors were honest, or that the content is true, and by itself it evidences neither understanding nor quality.

**Correction, 2026-12-20 (njål):** The essence line originally claimed that a verifiable artifact proves honesty. That claim is withdrawn. A signed and anchored record can still contain deliberate omissions and false statements. Genesis does not prove honesty; it makes disclosed work independently checkable, with its limitations visible.

Everything in this plan follows from that line: Genesis does not get stronger claims as it grows. It gets more places where the same claim — *this is how the artifact came to be, under this mandate, through these decisions, adopted by this hand* — can be produced and checked.

## The core does not change

The contract is the genesis-record format and its checker, as published in this repository. Expansion adds **surfaces**, not a new core: one core, three boundaries. This is the boundary-translation principle applied to Genesis itself — preserve the workload's expected world, translate only the boundary against the machine that actually exists. The record a surface produces must pass the same checker, byte for byte, as a record produced by the command-line tools. A surface that emits a divergent format is not an expansion; it is a fork, and it fails the plan.

## Surface 1 — Genesis as MCP tools (first)

Genesis becomes five tools on the REHT MCP server (`mcp.reht.dev`):

- **`genesis.capture`** — open a record bound to a mandate. The mandate is authored and digest-locked *before* the work it governs.
- **`genesis.decide`** — append a steering decision to the record's hash-chained trace *while the work happens*: the choice, the rejections, the correction, bound to the artifact's state at that moment.
- **`genesis.verify`** — run the canonical checker against the record and return its actual verdict, including what the record does *not* prove.
- **`genesis.adopt`** — sign the adoption. Adoption is an explicit act by an identified hand over exact digests (record digest, artifact digest, adoption-view digest); the tool refuses without an explicit adoption payload and records exactly what was signed. It never signs on anyone's behalf.
- **`genesis.view`** — render the deterministic adoption view: the exact human-readable document the adopter reviews, whose digest the adoption binds.

The point of the MCP surface is *when* provenance comes into existence. Retrospective reconstruction is G1–G2 work: honest, but rebuilt from memory and logs. Tools that sit inside the working session capture the trace as it happens, in whatever harness the steering hand is using — the provenance is a by-product of the work, not a report written after it.

## Surface 2 — Genesis as a GitHub App (second)

A GitHub App in the same family as the REHT Code QC app, for the place where most steered code work is already received and judged:

- It follows pull requests and builds the record from the **actual trace** — commits, reviews, CI results, the linked mandate — rather than from a form the author fills in.
- It renders the deterministic adoption view into the pull request, and presents the record in the PR **Artifacts** surface, where reviewers already look for evidence attached to the change.
- Adoption is one click on the rendered view, executed as the **C + D(c)** mechanism ("adoption with an external anchor", specified in the adoption-mechanism evaluation): GitHub OAuth identity, a signed receipt from the receiver, the receipt's digest anchored in a public transparency log (Rekor) at issuance — failing closed with `anchor_status: pending` if the log is unreachable — and the adoption object committed into the artifact's own repository with the adopter's token. The evidence then lives in three infrastructures with three different owners, and a third party can re-verify the whole chain with no live REHT system.

## Surface 3 — General tooling (third)

The CLI tools and checker already exist. What remains is reach:

- A **thin SDK** so other tools can emit and consume records without shelling out.
- The record as a **predicate** in the ecosystems Genesis is already designed as a semantic layer over — in-toto / SLSA attestations and SCITT transparency — so a Genesis record can travel inside existing supply-chain evidence instead of beside it.

## Sequencing, and why

MCP first, because it runs on our own infrastructure and REHT's own work is the first user: the mechanism is proven where we can watch it fail. The GitHub App second, because it is the public surface — other people's repositories, other people's review processes — and it should inherit a format that has already survived daily use. The SDK last, because a format earns an SDK by surviving both, not before. Each surface ships only when its records pass the same checker as the surface before it.

## Audiences beyond software

Genesis was born in a software dispute, but the shape it answers is older than software. Wherever three parties meet — **a human steering hand, a producing system, and a receiving institution that must judge the work** — the institution's question is the same: *was this actually steered, and by whom, and can I check?* The record does not answer whether the work is good. It gives the institution process evidence to ask better questions. The standing limit holds in every field below: **Genesis evidences traceable steering, never understanding or quality.** The viva still tests understanding. The record tells the examiners where to probe.

- **Academics.** A thesis carries a candidate's name; supervisors and examination committees must judge whether the candidate did the thinking. A Genesis record of the thesis's steering — research decisions, rejected directions, corrections under supervision — gives the committee the process, and the viva remains what tests the person.
- **Authors.** Publishers and originality disputes turn on who actually wrote and shaped a text. A record of the drafting's steering distinguishes the author's hand from the tool's output in a form a publisher can check, instead of a declaration neither side can verify.
- **Artists.** The art market already prices provenance of objects; it has no provenance of *process*. For work made with generative systems, a record of the artist's steering — selection, rejection, iteration — is the provenance of the process, in the market's own logic.
- **Musicians and composers.** Copyright offices already require documented human authorship for registration of AI-assisted works — but no evidence format exists to deliver that documentation in. A Genesis record is that format: the composer's steering, bound to the work, in a shape a copyright office can file and re-check.
- **Signing professionals — architects, engineers, physicians, lawyers.** For them adoption is already a legal act: they sign AI-assisted work and carry the liability for it. Genesis is the receipt for what they actually steered and verified — and what they did not. Lawyers are the field where the need is already proven in practice: courts have sanctioned filings containing AI-hallucinated citations, which is precisely a missing record of what the signing hand checked.
- **Journalists.** The receivers are the editor before publication and the reader after. A record can evidence the reporting's process — what was verified, what was rejected and why — **without exposing sources**: the trace is hash-bound and selectively disclosable, so the process can be shown while the source stays sealed.
- **Translators.** Human post-editing of machine translation is literally their product, and it is invisible in the delivery: the client receives a text, not the work. A record makes the post-editor's steering visible and billable as what it is.
- **Teachers and pupils below thesis level.** The institution's "did they write this" problem, at coursework scale. A record of the work's steering lets a teacher judge the process instead of policing the product — and lets an honest pupil prove the work was theirs.
- **Public caseworkers and administrators.** Administrative decisions require stated reasons and an accountable hand. Where AI systems draft or recommend, a record of the caseworker's actual steering is what makes the decision reviewable as *theirs* — the difference between a decision a named official took and one that merely passed through their desk.
- **Founders and grant applicants.** Funders fear ghost-written applications — and cannot currently distinguish them. A Genesis record of the founder's own steering through the application's making is a differentiator no ghost-writer can forge after the fact. REHT's own EIC application is a candidate carrier: the record would evidence the founder's hand in exactly the document that asks to be trusted.

## Honest limits

- **A record is never better than the trace it binds.** Genesis evidences the disclosed trace's integrity; a trace that omits the decisive moment evidences an incomplete history, consistently. Capture quality is the whole game, which is why the surfaces are ordered by how close they sit to the work.
- **Automatic capture yields G2–G3.** Records assembled from git and pull-request data are strong on chronology and binding, weaker on the reasoning inside the steering hand. Higher trace assurance comes from capture during the work (Surface 1), not from better scraping after it.
- **G4 still waits on independent anchoring.** An anchor in infrastructure the producer does not control is what lifts a record out of the producer's own systems. The anchoring route for the existing pilot record is an open decision (a KERBIQ evaluation is complete; the choice is the owner's), and no record claims G4 until the anchor exists and is independently verified.
- **No G-level is evidence of understanding.** This line is fixed, in every record, in both languages: the record verifies the integrity of a disclosed steering trace and a signed adoption. It does not verify depth of thought, factual correctness, or comprehension. Comprehension may be tested through the linked defence process — a separate dimension, never blended into the record's assurance.

---

*Expansion plan, 2026-12-20. Design and sequencing as approved by the owner. Surface 1 (MCP) is built first; the GitHub App is prepared, not registered; the SDK follows the format's survival on both.*
