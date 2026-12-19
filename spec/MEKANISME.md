# Genesis adopsjon — mekanismevurdering: lavest friksjon, mest etterprøvbarhet

**Oppdrag:** njål, 2026-12-19. Finn adopsjons-/signeringsmekanismen for Genesis-poster med minst mulig friksjon og mest mulig verifikasjon — tenk ut av boksen.

**Styrende avklaring (njål, 2026-12-19 17:26 CET):** «Poenget er sporbarhet og synlighet og verifikasjon i ettertid.» Mekanismen vinnes derfor ikke på signaturstyrke i øyeblikket, men på hvor fullstendig en **uavhengig tredjepart, senere**, kan rekonstruere og kontrollere kjeden selv: hvem adopterte hva (eksakte digester), når, under hvilket mandat — med evidensen fortsatt nåbar (offentlig eller tilgangskontrollert, men varig), og uten å være avhengig av produsentens ord. **Etterprøvbarhet er hovedkriterium. Friksjon er andre kriterium.**

**Målfunksjonen (njål, 2026-12-19 17:31 CET) — vurderingens uttalte formål, i denne rekkefølgen:**

1. **SYNLIGHET:** gjøre menneskets involvering, tankeprosess og iterasjoner med AI-en synlig.
2. **EVIDENS:** sikre at synligheten foreligger i en form som utgjør evidens (bundet, manipulasjonssikret, digest-eksakt), ikke bare en fremvisning.
3. **UAVHENGIG VERIFISERING:** uavhengige parter må kunne verifisere den.
4. **ETTERPRØVBARHET OG ÅPENHET:** den må forbli kontrollerbar i ettertid, og kontrollen må være åpen — hvem som helst med tilgang kan kjøre verifiseringen på nytt, ikke bare den opprinnelige mottakeren.

Anbefalingen er derfor mekanismen som best tilfredsstiller 1→4 **i sekvens**: synlighet som blir evidens, evidens som uavhengige parter kan verifisere, verifisering som forblir åpen og repeterbar over tid. En rute som vinner på signaturstyrke, men taper på punkt 3 eller 4, taper.

**Referanseramme:** genesis-record/0.2 (SPEC-KODE-v0): adopsjonen binder adoption-view-digest + artefakt-digest + record-digest (§3.8, §3.12); `identity_binding` er `{type, ref, identity_assurance}` med type ∈ `github | domain | institution | self_signed` (D2: GitHub-/domene-/institusjonsbundet der tilgjengelig, selvsignert eksplisitt svakere, **ingen sentral REHT-identitet**). Forsvar er en separat dimensjon og aldri en del av adopsjonen (D4). Ingen av rutene under beviser forståelse, lesing eller tankedybde — de beviser en adopsjonshandling utført av en kontoinnehaver over eksakte digester på et tidspunkt (ENTP). Det er alt adopsjon noensinne har kunnet bevise, og spesifikasjonen sier det i begrensningslinjen.

**Utgangspunktet — e-postruten som ble brukt i dag:** adopsjonserklæring med de tre digestene sendt fra `njaal@reht.dev` til ham selv (17:25:43 CET, verifisert i Sendt). Den fungerer, men har tre dokumenterte svakheter målt mot hovedkriteriet: (1) DKIM-signaturen er **ikke synlig på Sendt-kopien** — etterprøving krever den leverte kopiens Authentication-Results, altså at mottakereksemplaret bevares og finnes igjen; (2) evidensen bor i én postkasse, hos én leverandør, og er ikke finnbar for en tredjepart uten tilgang til den; (3) identiteten er kontobundet til én e-postkonto, og hele handlingen kostet flere steg med klipp-og-lim av eksakt tekst — med tilhørende feilrisiko i selve digestene.

---

## Vurderingskriterier og vekting

| # | Kriterium | Hva det måler |
|---|---|---|
| K1 | **Etterprøvbarhet (hoved)** | Kan en tredjepart verifisere adopsjonen senere, uten produsentens medvirkning eller produsentens levende systemer? |
| K2 | **Synlighet / sporbarhet** | Kan en tredjepart *finne* evidensen (i repoet, i en offentlig logg), eller må den overleveres av en part? |
| K3 | **Tidsbevis** | Hvor uavhengig og etterprøvbart er tidspunktet? |
| K4 | **Identitetsbinding** | Hvor sterkt er «hvem» bundet — og til hva (konto, nøkkel, institusjon)? |
| K5 | **Manipulasjonssikring** | Hva må brytes eller skrives om, av hvem, for å forfalske eller slette adopsjonen i ettertid? |
| K6 | **Holdbarhet / portabilitet** | Overlever evidensen at en plattform, en tjeneste eller et repo forsvinner? |
| K7 | **Friksjon (andre kriterium)** | Antall konkrete handlinger for njål, forutsatt innlogget der han vanligvis er innlogget. |
| K8 | **Byggekost v0** | Hva må faktisk bygges før første bruk. |

Skala 1–5 (5 best; for K7 er 5 = færrest steg).

---

## Rute A — GitHub-nativ adopsjon

Identiteten er adopsjonspersonens eksisterende GitHub-konto (`nsolland`, eventuelt `rrglab`): konto + 2FA/passkey, ingen ny nøkkel å forvalte. Tre varianter:

**A(i) PR-review «Approve».** Posten (eller adopsjonsobjektet) legges i en PR i artefaktets repo; njål godkjenner med formell Review → Approve. *Evidensobjekt:* GitHubs review-objekt — reviewer-konto, tidsstempel, PR-ens head-SHA på godkjenningstidspunktet. *Svakheter mot K1/K5:* en review binder seg til PR-ens diff/head, ikke direkte til record-/view-digestene, med mindre adopsjonsobjektet med digestene er en fil i PR-en og head er frosset; reviews kan dismisses og godkjenningstilstanden er muterbar (hendelseshistorikken består, men «nåværende tilstand» kan endres av repo-admin). Evidensen er dessuten bare nåbar for den som har tilgang til repoet. *Friksjon:* åpne PR → Review changes → Approve → Submit ≈ **3 klikk**, null skriving. *Byggekost:* 0.

**A(ii) Web-flow-commit av adopsjonsobjektet.** Njål oppretter/commiter adopsjonsfilen (med de tre digestene) via GitHubs web-UI eller API; GitHub signerer committen med sin web-flow-nøkkel («Verified»). *Evidensobjekt:* selve git-committen — et portabelt dataobjekt med GitHubs signatur over det eksakte innholdet, verifiserbar offline mot GitHubs offentlige nøkkel av alle som har en klon. Dette er den sterkeste enkeltvarianten i A: innholdsbindingen er eksakt (committen *er* digestene i kontekst), og git-objekter kan speiles fritt (Index-speilingen gjør allerede det). *Svakheter:* tidsstemplet er GitHubs committer-tid (må stole på GitHub); finnbarheten (K2) forutsetter repo-tilgang; repo-admin kan i prinsippet skrive om historikk, men speilkopier avslører det. *Friksjon:* navigere → opprette fil → lime inn innhold → commit ≈ **6+ handlinger med innliming** — den samme klipp-og-lim-risikoen som e-postruten. *Byggekost:* 0.

**A(iii) GitHub App / Artifact Attestations.** En «Genesis Adoption App» presenterer adopsjonsvisningen i PR/check-kontekst og registrerer klikket som en attestasjon. To undervarianter med svært ulik verdi: signerer appen med **sin egen nøkkel**, er vitnet produsenten selv (REHT driver appen) — ingen uavhengighetsgevinst, bare automatisering. Brukes derimot **GitHub Artifact Attestations** (Sigstore-basert), havner attestasjonen i **Rekor**, en offentlig transparenslogg — da nærmer A(iii) seg rute D(c) i etterprøvbarhet, men identitetsleddet er fortsatt «kontoen som utløste workflowen», og attestasjonen er bygd for byggeartefakter, ikke for en menneskelig adopsjonshandling over en visning. *Friksjon:* app-installasjon er engangs og tung (installere, velge repoer, godkjenne rettigheter); deretter ~1 klikk. *Byggekost:* høyest i A — app-registrering, webhook-håndtering, drift. **Ikke v0-materiale.**

**A samlet:** sterkest identitet av alle ruter (K4 = 5), null byggekost i (i)/(ii), men evidensen er plattformfanget: alt bor hos GitHub, og etterprøvbarheten for en tredjepart står og faller med repo-tilgang og GitHubs fortsatte eksistens i samme form.

## Rute B — JustTP-signering via mottaker

Mønsteret fra `receiver.reht.dev` / R-MCP-profilen: adopsjonspersonen autentiserer seg mot en mottaker; **mottakeren** utsteder en signert kvittering som binder view-digest + artefakt-digest + record-digest, adopsjonsidentitet og tidspunkt, og kvitteringen legges i en Merkle-transparenslogg med inklusjonsbevis. *Evidensobjekt:* kvitteringen — et selvstendig JSON-objekt, signert med mottakerens pinnede Ed25519-nøkkel, verifiserbar offline av hvem som helst som har kvitteringen og mottakerens offentlige nøkkel. Det er det best designede evidensobjektet av alle rutene: portabelt (K6 = 5), eksakt digestbundet, og loggens signerte checkpoints gir rekkefølge og tid.

*Det ærlige problemet er identitetsleddet.* Mottakeren kan ikke selv vite hvem som adopterer; identiteten må komme utenfra: (a) **pinnede personlige nøkler** (R-MCP-mønsteret for maskiner) — for et menneske er det nøkkelforvaltningen njål allerede har avvist som for vanskelig; (b) **GitHub OAuth** — identiteten er GitHub-kontoen, mottakeren registrerer den OAuth-verifiserte påstanden; (c) JWT-bearer mot en IdP — samme som (b) med mer maskineri. Med (b) er friksjonen: åpne adopsjonsside → GitHub OAuth (samtykke første gang, deretter sesjon) → les visningen → klikk «Adopter» ≈ **3–4 handlinger, null skriving**.

*Uavhengighetsforbeholdet:* mottakeren driftes av REHT — det er produsenten selv. Skillet er reelt, men det er **domeneseparasjon** (egen nøkkel, egen tjeneste, egen logg), ikke organisatorisk uavhengighet. En produsent som vil skrive om loggen i ettertid, kan det — med mindre loggens checkpoints forankres utenfor produsentens systemer. Det er nøyaktig her rute D kommer inn. *Synlighet (K2)* er rutens svakeste punkt: kvitteringen må overleveres eller speiles for å finnes av en tredjepart; den er ikke offentlig finnbar av seg selv. *Byggekost:* middels — mottakeren finnes, mønsteret finnes (`/v1/observe`-flaten fra R-MCP fase 2), men `/v1/adopt` + OAuth er nytt.

## Rute C — Kombinasjon: GitHub-identitet + mottakerkvittering + repo-forankring

Komposisjonen fra oppgaven: GitHub OAuth-identitet → adopsjonsside på reht.dev som viser **den faktiske adopsjonsvisningen** (det mennesket skal se, ikke JSON) → ett klikk → mottakeren utsteder signert kvittering (rute B) → adopsjonsobjektet commites **i artefaktets repo** i samme flyt.

Det avgjørende grepet: committen i repoet lages via GitHub API med **adopsjonspersonens eget OAuth-token**. Da er committen forfattet av njåls konto og signert av GitHubs web-flow — altså A(ii)s evidenskvalitet — uten at njål limer inn noe som helst. Det ene klikket produserer begge ben: mottakerkvitteringen (produsentuavhengig objekt, portabelt) og repo-committen (synlig der artefaktet bor, GitHub-signert). Kryssbindingen gjør resten: kvitteringen inneholder repo-commitens SHA; adopsjonsobjektet i committen inneholder kvitteringens digest. Å skrive om den ene siden alene etterlater en inkonsistens den andre siden avslører.

*Tidsklammen:* OAuth-hendelsen hos GitHub skjer før kvitteringen; repo-committen hos GitHub skjer etter og inneholder kvitteringens digest. Adopsjonen er dermed klammet mellom to GitHub-tidsstempler, i tillegg til mottakerens eget tidspunkt — mottakerens klokke alene bærer ingenting.

*Friksjon:* identisk med B for brukeren — **3–4 handlinger** (åpne lenke, OAuth, les, klikk). Repobenet koster null ekstra brukerhandlinger fordi systemet gjør det med tokenet fra samme OAuth-flyt. *Svakheter:* OAuth-tokenet trenger skrivetilgang til det ene repoet (se feilmodi); flyten har flere bevegelige deler enn B alene. *Byggekost:* B + ett API-kall-ledd.

## Rute D — Ekstern forankring / notar (njåls tillegg, 17:28 CET)

Ideen: evidensen skal bo **utenfor både produsentens og adopsjonspersonens egne systemer**. Adopsjonen (med digestene) sendes til en ekstern, uavhengig tjeneste; tjenesten registrerer digestene + ankomsttid og returnerer sin egen signerte kvittering. Tre varianter, fra mest bokstavelig til mest moderne:

**D(a) Notar-postkasse hos en annen part.** En dedikert mottakerpostkasse/-tjeneste drevet av en annen organisasjon tar imot adopsjons-e-posten, logger SHA-digester + ankomsttid, og svarer med en signert kvittering. *Styrke:* et virkelig uavhengig vitne med eget tidspunkt (K3 = 4), og friksjonen er nær null — én e-post. *Ærlige svakheter:* det finnes **ingen slik tjeneste for Genesis i dag**; avhengigheten er organisatorisk, ikke teknisk — den andre partens ærlighet, nøkkelforvaltning og fortsatte eksistens blir selve tillitsgrunnlaget, og forsvinner parten, svekkes verifikasjonskjeden til «vi har en signatur vi ikke lenger kan binde til noen». Og e-postrundturen beviser ankomst hos den serveren — identiteten er fortsatt bare avsenderkontoen (K4 = 2), samme svakhet som dagens e-postrute.

**D(b) RFC 3161 TSA — det ikke-e-postbaserte motstykket.** En Time Stamp Authority signerer et tidsstempeltoken over en digest: bevis på at digesten eksisterte på tidspunkt T, etter TSA-ens klokke og nøkkel. Tokenet er selvstendig og offline-verifiserbart mot TSA-ens sertifikatkjede. *Styrke:* standardisert, billig, finnes som offentlig infrastruktur i dag, null friksjon (systemet sender digesten automatisk). *Grense, sagt rett ut:* en TSA beviser **eksistens på et tidspunkt, ikke en handling av en person**. Den ankrer et adopsjonsobjekt; den vitner ikke om adopsjonen. K4 = 1 — og det er ikke en feil, det er leddets definerte jobb i en komposisjon.

**D(c) Transparenslogg med inklusjonsbevis — den moderne formen.** Adopsjonsobjektets digest legges i en offentlig append-only-logg (Sigstore **Rekor** er den levende instansen; **SCITT** er arkitekturen Genesis-spesifikasjonen allerede peker på som tiltenkt transparensrute, men ingen allment tilgjengelig SCITT-logg finnes å submittte til i dag). Returen er et inklusjonsbevis mot loggens signerte trehode. *Styrke:* høyest etterprøvbarhet av alle enkeltelementer i hele vurderingen — hvem som helst, uten konto og uten produsentens systemer, kan verifisere at digesten står i loggen, og konsistensbevis mellom trehoder gjør stille omskriving praktisk umulig å skjule (K1 = 5, K2 = 5, K5 = 5). *Grense:* som TSA-en ankrer loggen digester, ikke identiteter (K4 = 1 alene). Offentlig logg betyr også at digesten er offentlig for alltid — for Genesis-poster er det ønsket synlighet, men det må være et bevisst valg per post.

**D samlet:** D er ikke en adopsjonsmekanisme; D er **forankringslaget** de andre rutene mangler. Alene løser D verken identitet eller handling. Men D(b)/D(c) finnes som reell offentlig infrastruktur nå, koster adopsjonspersonen nøyaktig null ekstra handlinger når systemet submitter automatisk, og fjerner den strukturelle svakheten i både A (plattformfangst) og B (produsentdrevet logg): selv om GitHub og REHTs mottaker begge forsvant, beviser tokenet/inklusjonsbeviset — holdt av adopsjonspersonen og speilet i Index — at adopsjonsobjektet med disse digestene eksisterte på tidspunkt T.

---

## Poengtabell

| Rute | K1 Etterprøv. | K2 Synlighet | K3 Tid | K4 Identitet | K5 Manip.sikring | K6 Portabilitet | K7 Friksjon | K8 Byggekost |
|---|---|---|---|---|---|---|---|---|
| E-post (dagens) | 2 | 1 | 3 | 2 | 2 | 2 | 2 (≈5 steg m/ liming) | 5 (0) |
| A(i) PR Approve | 3 | 3 | 3 | 5 | 3 | 2 | 4 (3 klikk) | 5 (0) |
| A(ii) Web-commit | 4 | 3 | 3 | 5 | 4 | 3 | 2 (6+ m/ liming) | 5 (0) |
| A(iii) App/attest. | 3–4 | 3 | 4 | 4 | 4 | 4 | 3 (tung installasjon, så 1 klikk) | 1 (høy) |
| B Mottaker (OAuth) | 4 | 2 | 3 | 4 | 4 | 5 | 4 (3–4 handlinger) | 3 (middels) |
| C Kombinasjon | 5 | 4 | 4 | 5 | 5 | 4 | 4 (3–4 handlinger) | 2 (middels+) |
| D(a) Notar-postkasse | 3 | 2 | 4 | 2 | 3 | 3 | 5 (1 e-post) | 2 (annen part finnes ikke) |
| D(b) TSA 3161 | 4 | 1 | 5 | 1 | 4 | 4 | 5 (0 ekstra) | 4 (lav) |
| D(c) Transparenslogg | 5 | 5 | 5 | 1 | 5 | 5 | 5 (0 ekstra) | 4 (lav) |
| **C + D(c)** | **5** | **5** | **5** | **5** | **5** | **5** | **4 (3–4 handlinger)** | **2 (middels+)** |

Les tabellen slik hovedkriteriet krever: ingen enkeltrute scorer 5 på både identitet (K4) og uavhengig etterprøvbarhet (K1/K3). A eier identiteten, D eier forankringen, B eier evidensobjektet, og C er komposisjonen som binder dem. **C + D er ikke to ruter stablet; det er ett ledd fra hver av de fire, der hvert ledd gjør nøyaktig den jobben de andre ikke kan.**

## Direkte sammenligning: D mot C

D alene mot C alene er et kategoriskilt par: C svarer på *hvem gjorde hva* (identitet + handling + visning), D svarer på *når fantes dette, bevist av noen utenfor* (tid + eksistens + uavhengig vitne). D uten C etterlater en perfekt forankret digest som ingen kan binde til njål sterkere enn en avsenderkonto. C uten D etterlater en sterk adopsjon hvis eneste eksterne vitne er GitHub, og hvis logg bor hos produsenten. De komponerer derfor ikke bare «godt» — de dekker hverandres navngitte svakheter, og D-leddet koster brukeren null: forankringen skjer maskinelt i samme sekund som kvitteringen utstedes.

---

## Anbefaling

**Anbefalt: C + D(c) — «Adopsjon med eksternt anker».** Målt mot målfunksjonens sekvens er dette den eneste komposisjonen som bærer alle fire ledd uten brudd: adopsjonssiden med den deterministiske visningen gir **synlighet** (1) — menneskets mandat, valg og forkastelser er det som vises og vedtas, ikke en JSON; mottakerkvitteringen med eksakt digestbinding gjør synligheten til **evidens** (2); kvittering + offentlig logginnlegg + GitHub-signert commit gir **uavhengig verifisering** (3) — tre infrastrukturer, tre eiere, ingen av dem produsentens ord; og fordi loggen er offentlig, kvitteringen portabel og kontrolløren (`verify_genesis.py`) kan kjøres av hvem som helst mot speilede kopier, forblir verifiseringen **åpen og repeterbar i ettertid** (4). GitHub OAuth-identitet og adopsjonsvisning på reht.dev, ett klikk, mottakerkvittering fra den eksisterende mottakeren, kvitteringens digest forankret i en offentlig transparenslogg (Rekor) i utstedelsesøyeblikket, og adopsjonsobjektet committet i artefaktets repo med adopsjonspersonens eget token. Evidensen lever deretter tre steder med tre ulike eiere av infrastrukturen: repoet (GitHub), den offentlige loggen (Sigstore), og kvitteringen (holdt av adopsjonspersonen, speilet i Index). En tredjepart kan verifisere hele kjeden med null levende REHT-systemer og null GitHub-konto: sjekk inklusjonsbeviset i loggen, sjekk kvitteringens signatur og digest mot loggført digest, sjekk committen i en repo-klon, kjør `verify_genesis.py`.

**Runner-up: B + D(b) — mottakerkvittering med TSA-anker, uten repo-benet.** Samme side, samme klikk, samme kvittering, men forankret med et RFC 3161-token i stedet for logginnlegg, og uten commit i artefaktets repo. Den taper på synlighet (adopsjonen er ikke synlig der artefaktet bor, K2) og på tidsklammen (ingen GitHub-tidsstempler rundt handlingen), men evidensobjektet er like portabelt, og TSA-ruten er enklere å bygge enn Rekor-innlevering. Velges hvis repo-skriving via bruker-token viser seg for grov i rettigheter (se feilmodi).

**Nullbygg-alternativet, for protokollen:** A(ii) alene — web-commit av adopsjonsobjektet — er den sterkeste ruten som krever ingen bygging i det hele tatt, og er et ærlig fall tilbake hvis hele mekanismen må vente. Dagens e-postrute er svakere enn A(ii) på nesten alle kriterier og bør ikke gjentas som mønster.

### v0-skisse for anbefalt rute (kun design — ingen kode, ingen registrering)

**Komponenter:**
1. **Adopsjonsside** på reht.dev: rendrer `adoption_view` for posten (samme deterministiske rendering som spesifikasjonens §3.12), med én knapp: «Adopter denne posten». Ingen JSON vises som beslutningsgrunnlag.
2. **Mottakerflate `POST /v1/adopt`** på den eksisterende mottakeren (`receiver.reht.dev`), som egen flate med egen nøkkel — samme mønster som `/v1/observe` fra R-MCP fase 2. Verifiserer GitHub OAuth-token mot GitHub, krever at innlogget konto matcher forventet adopsjonsperson for posten, utsteder kvittering, legger den i transparensloggen.
3. **Forankringsklient** i mottakeren: submitter kvitterings-digesten til Rekor ved utstedelse; inklusjonsbeviset legges inn i kvitteringen før den returneres. Faller Rekor ned, utstedes kvitteringen med `anchor_status: pending` og forankres ved gjenoppretting — posten får **ikke** kalle seg forankret før beviset finnes (samme fail-closed-disiplin som resten av Genesis).
4. **Repo-ben:** med adopsjonspersonens OAuth-token opprettes via GitHub API en commit i artefaktets repo som legger til `genesis/<record-name>.adoption.json` (adopsjonsobjektet inkl. kvittering + inklusjonsbevis). API-committer er GitHub-signerte og forfattet av tokenets konto.
5. **Postfinalisering** (eksisterende flyt): produsenten fyller `signature.adoption` med metode- og evidensreferansene under, setter status `SIGNED`, bytter begrensningslinje til signert variant, kjører kontrolløren, pusher til traxin + Index med tilbakelesing.

**Adopsjonsflyten for njål — 5 steg:**
1. Åpne adopsjonslenken (fra chat eller PR).
2. «Logg inn med GitHub» — samtykke kun første gang; ellers eksisterende sesjon.
3. Les adopsjonsvisningen (mandat, artefakt, avgjørende valg, forkastelser, verifikasjon, begrensninger).
4. Klikk «Adopter denne posten».
5. Kvitteringssiden viser de tre verifikasjonslenkene: repo-committen, Rekor-innlegget, kvitteringsnedlasting. Ferdig. Ingen skriving, ingen nøkler, ingen e-post.

**Evidensobjekt — spesifikasjonsdelta (forslag til utvidelse av `signature.adoption` i genesis-record/0.2; `statement_version` forblir `adoption/0.2`, metoden er et additivt felt):**

```json
"adoption": {
  "statement_version": "adoption/0.2",
  "statement": "<uendret adopsjonserklæring>",
  "artifact_digest": "<sha256>",
  "view_ref": "<adoption view>",
  "view_digest": "<sha256>",
  "identity_binding": { "type": "github", "ref": "nsolland", "identity_assurance": "platform_bound" },
  "adopted_at": "<mottakerens tidspunkt, klammet av GitHub-tidsstempler>",
  "method": {
    "id": "genesis-adoption-method/0.1",
    "legs": ["github_oauth_identity", "adoption_view_page", "receiver_receipt", "external_anchor", "repo_commit"]
  },
  "evidence": {
    "receiver": { "receiver_id": "<mottakerens pinnede identitet>", "receipt_digest": "<sha256>", "log_inclusion": { "leaf_index": 0, "checkpoint_digest": "<sha256>" } },
    "external_anchor": { "kind": "rekor", "entry_uuid": "<uuid>", "log_index": 0, "integrated_time": "<tid>", "inclusion_proof_digest": "<sha256>" },
    "repo_commit": { "repo": "nsolland/traxin", "sha": "<commit>", "path": "genesis/<record-name>.adoption.json" },
    "oauth": { "provider": "github", "login": "nsolland", "user_id": 0 }
  },
  "signature": "<mottakerkvitteringens referanse/digest — adopsjonspersonen signerer ikke selv>"
}
```

Merk ærligheten i siste felt: i denne metoden finnes det **ingen adopsjonsperson-signatur** i kryptografisk forstand. Beviset er kjeden — OAuth-identitet + mottakersignatur + offentlig logg + GitHub-signert commit — og `signature`-feltet peker på kvitteringen i stedet for å late som en nøkkel ble brukt. Det er egenskapsseparasjon anvendt på vår egen mekanisme.

**Feilmodi, navngitt:**
- **GitHub-kontokompromittering** er hovedrisikoen i alle GitHub-identitetsruter: den som kontrollerer kontoen, kan adoptere. Mottiltak: passkey/2FA på kontoen (njåls ansvar), og spesifikasjonens utfordringsprosess (§3.14) + forsvarsdimensjonen er remedieringslaget — en bestridt adopsjon avgjøres ikke av mekanismen alene.
- **OAuth-tokenets rekkevidde:** repo-skriving er en grov rettighet. v0 bruker tokenet én gang i flyten og lagrer det ikke; viser det seg for grovt, er runner-up (B + D(b)) degradéringsstien — repo-benet faller bort, resten står.
- **Mottakerkompromittering:** en kompromittert mottakernøkkel kan utstede falske kvitteringer — men ikke tilbake-datere dem inn i den offentlige loggen eller i GitHubs commit-historikk; forankringen avgrenser skaden til fremtidige utstedelser frem til rotasjon.
- **Rekor-utilgjengelighet:** se komponent 3 — `anchor_status: pending`, aldri påstått før bevist.
- **Repo-sletting / GitHub-tap:** kvitteringen + logginnlegget bærer kjeden alene; commit-benet er redundans, ikke en forutsetning.
- **Mottakeren forsvinner:** kvitteringer som allerede er utstedt og forankret forblir fullt verifiserbare offline; bare nye adopsjoner stopper.

**Hva dette ikke løser, gjentatt til slutt fordi det er poenget med hele Genesis:** mekanismen beviser at `nsolland`-kontoen adopterte nøyaktig denne visningen og dette artefaktet, på dette tidspunktet, bevist av tre infrastrukturer. Om njål leste visningen med forståelse, beviser den ingenting om — det er forsvarsdimensjonens jobb, og den forblir separat, slik spesifikasjonen krever.

---

*Vurdering utført 2026-12-19. Kun design: ingen app registrert, ingen kode skrevet, ingen ekstern kontakt tatt. E-postadopsjonen av Capture-piloten (17:25:43 CET) står som gjennomført etter den gamle ruten; denne vurderingen gjelder mekanismen for fremtidige adopsjoner, og eventuelt en forsterket forankring av pilotposten etter samme mønster dersom njål ønsker det.*
