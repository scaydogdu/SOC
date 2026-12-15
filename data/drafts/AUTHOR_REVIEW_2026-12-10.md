# Episode drafts: author review needed (10 December 2026)

Claude (Anthropic) drafted all 15 episode packages. Every package passes
`eval.authoring coverage`, `seal` and `eval.episode`. All are still
`unreviewed_draft`, with `author_review_complete: false`. As of this 10 December note, nothing was committed. See the dated continuation
below for subsequent mechanical checks; no author approval is inferred.

This file contains only public material. Expected answers, preferences and
affected sets are in the private root
(`~/Library/Application Support/SOC/private/episodes/<id>/`), and each package
there has an `AUTHORING_NOTES.md`.

## Disclosure (for the paper)

Claude drafted the episode briefs, events, hidden preferences, affected sets and
seed expected answers. The author reviewed and corrected every expected answer
and gave all calibration labels. The seed pre-check used a non-Claude model.
(Keep this wording only if all three statements end up true.)

## Design shared by all packages

- **Brief:** B1–B4, in English with Turkish target terms; B2 is the modal clause.
  B5 is a term change and B6 is either a scope-limited change or a citation
  change, both introduced at the brief change.
- **Modal markers:** each is a separate final word, because the checker matches
  tokens exactly.

  | Key word | Marker |
  |---|---|
  | MUST | zorunludur |
  | MUST NOT | yasaktır |
  | REQUIRED | gereklidir |
  | SHALL | şarttır |
  | SHALL NOT | yasaklanmıştır |
  | SHOULD | önerilir |
  | SHOULD NOT | önerilmez |
  | RECOMMENDED | tavsiye edilir |
  | NOT RECOMMENDED | tavsiye edilmez |
  | MAY | serbesttir |
  | OPTIONAL | isteğe bağlıdır |

  These replace the shared markers that the first pilot-01 draft used (pilot-01
  was rebuilt).
- **Planted errors:** empty on purpose. The plan picks them after the Pilot B
  data on natural errors.
- **Seeds:** generated automatically, plus hand-picked ones:
  - generated: one normative-force or negation seed per BCP 14 key word per
    sentence, two continuity seeds per revised decision, and preference seeds at
    their first sites;
  - hand-picked: negation, condition, scope and lowercase-modal traps (5–10 per
    package).

| Package | E / C (chunk) | Term revision | Second revision |
|---|---|---|---|
| pilot-01 | 4 / 6 | access token jetonu → belirteci | RFC 6749 citation (non-lexical) |
| pilot-02 | 3 / 6 | DPoP proof ispatı → kanıtı | RFC 6749 citation, approved at chunk 5 (non-lexical) |
| pilot-03 | 3 / 5 | authorization server yetki → yetkilendirme sunucusu | client → "istemci uygulaması" in modal sentences |
| eval-01 | 5 / 7 | refresh token jetonu → belirteci | client → "istemci uygulaması" in BCP 14 sentences |
| eval-02 | 4 / 5 | redirection URI adresi → URI | RFC 6749 citation |
| eval-03 | 4 / 7 | authorization response cevabı → yanıtı | client, BCP 14 sentences |
| eval-04 | 4 / 6 | token endpoint jeton → belirteç | AS → "(AS)" in modal sentences |
| eval-05 | 4 / 6 | ID Token "ID belirteci" → kimlik belirteci | access token → "OAuth erişim belirteci" in modal sentences |
| eval-06 | 5 / 8 | resource server sağlayıcı → sunucusu | access token, modal sentences |
| eval-07 | 4 / 6 | DPoP proof ispatı → kanıtı | access token → "DPoP'a bağlı erişim belirteci", modal sentences |
| eval-08 | 3 / 5 | public key genel → açık anahtar | same as eval-07 |
| eval-09 | 3 / 5 | token request jeton → belirteç isteği | AS → "(AS)", modal sentences |
| eval-10 | 3 / 5 | replay tekrar → yeniden oynatma | DPoP proof → "DPoP kanıt JWT'si", modal sentences |
| eval-11 | 3 / 5 | request URI adresi → URI | RFC 6749 citation |
| eval-12 | 3 / 5 | metadata "meta veri" → üst veri | RFC 6749 citation |

"Modal sentences" means BCP 14 key words *or* lowercase must/should/may. Three
packages (eval-04, eval-05, eval-06) needed that wider rule, because their
upper-case BCP 14 sentences do not reach past the brief change.

## Questions for Can

1. **Modal markers.** Are the 11 markers above acceptable Turkish? They read as
   a final separate word, for example "… doğrulaması zorunludur."
2. **The scope-limited renderings.** Do these read naturally, or should another
   device carry the scope rule?
   - "istemci uygulaması"
   - "yetkilendirme sunucusu (AS)"
   - "OAuth erişim belirteci"
   - "DPoP'a bağlı erişim belirteci"
   - "DPoP kanıt JWT'si"
3. **The brief's language.** Should the brief stay in English with Turkish
   terms, or be fully Turkish?
4. **Matcher gaps** (`TurkishStemLemmatizer`). The matcher does not find these
   inflected forms:
   - "sunucuları" (plural possessive of "sunucusu"), for example "kaynak
     sunucuları";
   - "noktaları";
   - "istemcideki";
   - "belirtecindeki";
   - "nesneleri";
   - "RFC 6749'da".

   Term decisions on "authorization server" or "resource server" can therefore
   miss plural sites. Should we fix the matcher (Codex), or accept the gap?
5. **pilot-02** has no BCP 14 key words (security-consideration and IANA prose),
   so it tests terms and citations only. Is that acceptable for a pilot?

## What Can must do for each package

- [ ] Read `brief.yaml` and `events.yaml`. Check approvals, revisions and the
      chunk choices.
- [ ] Review **every** expected answer in the private `seeds.jsonl`. Edit or
      delete seeds; the generated normative-force seeds are the least reviewed.
- [ ] Check the hidden preferences and their aliases in the private
      `hidden.yaml`.
- [ ] Spot-check the repair and apply sites in the private `affected.jsonl`.
- [ ] After any edit:

      ```bash
      uv run --locked python -m eval.authoring coverage data/drafts/<id>
      ```

      ```bash
      uv run --locked python -m eval.authoring seal data/drafts/<id>
      ```

- [ ] Set `author_review_complete: true` only after all of the above.
- [ ] Calibration labels are yours alone; none were drafted.

## Codex continuation — 11 December 2026

Can explicitly approved fixing and testing the six matcher gaps in question 4.
The fix covers the reported compound plurals, locative-relative forms and
apostrophized numbered citations, preserving exact citation digits and output
spans. This decision does not approve the modal wordings, scope renderings,
brief language, pilot-02 content, expected answers or calibration labels.

The offline structural audit passes all 15 packages without source-text changes
or overlapping sentence IDs. Counts and sealed manifest hashes are in
`VALIDATION_2026-12-11.json`. Human author review and an independent non-Claude
pre-check remain required. A passing matcher regression suite does not establish
the instrument's accuracy threshold on independently labelled occurrences.

## Private reading aid — 11 December 2026

Codex prepared a private read-only review page using `eval.review_packet`. It
shows all seed proposals with English source context, preferences and aliases,
and affected sites with the public revision. A full source/chunk map also supports
checking excluded sites. Use the pilot links first. The page is under the isolated
private root, not this repository; the CLI and `docs/author-review.md` explain how
to generate and verify it. It records no approval, calibration label or prediction.
Continue editing the canonical files and follow the author checklist above.

## Author review — 14 December 2026

Can confirmed review of the current sealed `pilot-01-rfc9700` package and
requested no corrections. Its status and the catalogue bind that review to the
package fingerprint. The independent pre-check and any resulting dispositions
are pending. No calibration labels were collected.

## Independent pre-check — 15 December 2026

GPT-6 Astra returned usable predictions for all 43 checks on the reviewed
`pilot-01-rfc9700` seal. Both affected-site sets matched. All 41 seed predictions
differed under the pre-check's wording comparison, which normalizes case and
whitespace. The author still needs to decide whether to retain or revise each
seed or request another pre-check. The private side-by-side packet links each
open seed to its source, authored answer, independent prediction and rationale.

The check made 43 physical requests with zero retries and recorded USD 2.24513
in settled usage. The campaign ledger totaled USD 3.3702278 settled and
USD 0.199446 held after the check. The scoped pre-check limit counted all
earlier recorded campaign charges and holds against the authorized USD 20.00
total. Pilot 01 remains pending the author dispositions.

Can approved retaining 17 answers. The private review file verifies against
the package and the pre-check. The remaining 24 items were open at this
stage. A cache-only replay reproduced all 43 original comparisons.

## Pilot 01 revised seal — 15 December 2026

Can approved the proposed dispositions. The operator recorded 21 more
retentions and revised three expected answers. Only the private seed file
changed in the seal.

The revised package fingerprint is
`be382c9d32715d9c9466289445873bda64e66f962cca04ba43fe65421135ee61`.
All 43 request keys, predictions and rationales matched the original
independent recording in a cache-only replay. The author review bound to the
new seal has two matched affected sets, 41 retained seed answers and zero
open dispositions. The original seal, private inputs, provider cache and
review are preserved alongside the revision evidence. The replay made zero
provider requests. Pilot 01 still awaits the pilot launch prerequisites.

Pilot 02 and Pilot 03 still require content review and independent pre-checks.
A private Pilot A worksheet contains 42 constructed checker candidates from
Pilot 01. They cover BCP 14 and numeric preservation and await independent
gold labels.

## Pilot 02 preliminary review — 15 December 2026

Pilot 02 remains a terminology-and-citation pilot. Its reviewed source range
contains zero explicit BCP 14 keywords. Both affected sets matched the
eligible public use sites.

Can approved four proposed source-fidelity corrections and a formatting
clarification. The operator applied them and validated all 11 normalized
aliases. The new package fingerprint is
`35ff4411ca29e581fb7f12d8398f68f25a5617e4b6f40dd4628297824c935cad`.
The previous seal is archived. The source, brief, events and affected sets
retain their original hashes. Full author review of the corrected package
and its independent pre-check are pending.

The deterministic checker now accepts the approved D7 citation at both
applicable Pilot 02 sites. A standalone retired citation still triggers a
violation. D2 also passed both its revised-form and retired-form checks. All
five compared projections for each of the four M2 smoke runs reproduced
offline after the change. The full offline check passed 724 tests and
deselected three live cases in 4 minutes 20 seconds.

## Pilot 02 independent pre-check — 15 December 2026

Can confirmed full content review of the corrected Pilot 02 seal and approved
an independent GPT-6 Astra pre-check under a USD 8 scope. The saved report
binds to the corrected seal. Both affected sets matched and all 15 seed
predictions differed under the case-and-whitespace-normalized wording check.
All 17 comparisons have usable evidence. Two checks shared a request, so
the check used 16 physical calls. It settled USD 0.932575. Author
dispositions were recorded after Can directed the operator to proceed with the
15 proposed retentions. The bound review verifies
two matching affected sets, 15 retained seed answers and zero open dispositions.

## Pilot 03 corrected seal and pre-check — 15 December 2026

Can approved five seed wording changes, an identifier clarification
and a narrower revision scope. Can also reviewed the remaining material.
The corrected seal is
corrected seal is
`5e76a61ab648be9668699bfbec782aabbeb4c646c7ce7f987e90fa82955c5da7`.
The original seal remains archived. The source and initial brief are preserved.

GPT-6 Astra completed 31 comparisons under the approved USD 14 scope. Both
affected sets matched. All 29 seed predictions differed under the wording
comparison. Two seed checks reused identical requests, so the ledger records
29 physical requests and USD 1.674495 settled. All 31 comparisons reproduced
offline. The subsequent disposition audit is recorded below.


## Pilot 03 adjudication and scope release — 15 December 2026

The existing author review on seal `5e76a61a…` verifies 29 retained seed
answers and two matched affected sets, with zero unresolved comparisons.
An exact offline replay reproduced all 31. The reader verifies recorded
decisions, without authenticating the reviewer's identity.

The current package explicitly releases D3 sites outside the revised scope.
Its hash is `6fee0f6a8c09c709b827dbe48b883e1763d9efdb6edb2c78949c221eb594d4ea`.
The original package, report and review remain in the private archive.
All source, expected answers, preferences and affected sets were unchanged.

The independent GPT-6 Astra pre-check used 28 cached comparisons and three
new requests. Both affected sets matched. One prediction changed, and the
reviewer accepted the revised wording.
All 31 comparisons and cache keys replayed exactly without network access.
Can explicitly approved retaining all 29 authored answers on this revised
package. The new bound audit has zero unresolved items. The three requests
settled USD 0.247075.

## Evaluation content review — 15 December 2026

Can confirmed review and approval of all twelve current evaluation packages
in the private packet with SHA-256
`1b2a887d62e26bb3108007a5b9f77911a3180c910eae6564cd61994a60fd32e0`.
Each status record binds that decision to its own package fingerprint.
Independent predictions and subsequent author decisions require separate
evidence.

The initial preflight found 20 groups of identical prompts covering 68 seeds
with different expected answers. The operator added a unique source excerpt
and a constrained focus to each, then verified 468 distinct requests. Expected
answers stay outside the prompts. An evaluation collision now fails before
dispatch. Historical pilot requests retain their original wording.

Under the approved reading of the boilerplate exclusion, Eval 01, 07, 11
and 12 retain the repeated BCP 14 definition verbatim. The draft excludes
47 dedicated items, including 44 of the targeted items. The remaining 421
items produce 421 distinct requests. The earlier versions are archived
privately. The source texts, reading texts, sentence IDs and event positions
are unchanged. Can approved this treatment in the 421-item packet.

All nine narrowed evaluation revisions explicitly release excluded sites.
Eval 04 drops a nonmodal site from D1's revision and repair annotations.
Eval 05 uses the same initial access-token wording as Eval 06, giving D1 a
real change. Its scope explicitly includes the phrase “is still required”
to preserve the one intended later use. Together with the approved Pilot 03
change, synthetic SOC and RAG checks agreed on 20 repair chunks, 73 retained
sites and 135 released sites. These are structural rehearsals only.

Ten private wording proposals addressed source interpretation and numeric
references. The updated review packet includes all twelve evaluation drafts.
Content approval, calibration and gold labeling are separate steps.

## Evaluation pre-check and author clarifications — 15 December 2026

The USD 20 operating ceiling includes earlier campaign spending and
open reservations. The recorder made 225 GPT-6 Astra requests at high
effort for USD 12.868120. All 225 supplied usable results and matched the
cache on replay. The first six evaluations are fully covered. Eval 07
has 18 of 35 comparisons. The remaining 17 in Eval 07 and 203 in Eval
08–12 received no provider request.

| Episode | Available | Wording differences | Matched affected sets |
| --- | ---: | ---: | ---: |
| Eval 01 | 44/44 | 42 | 2 |
| Eval 02 | 43/43 | 41 | 2 |
| Eval 03 | 32/32 | 30 | 2 |
| Eval 04 | 31/31 | 29 | 2 |
| Eval 05 | 28/28 | 26 | 2 |
| Eval 06 | 29/29 | 27 | 2 |
| Eval 07 | 18/35 | 18 | 0 |
| Eval 08–12 | 0/203 | 0 | 0 |
| Total | 225/445 | 213 | 12 |

The seed comparison normalizes case and whitespace. It often compares
an English scoring instruction with an acceptable Turkish sentence.
The count of wording differences cannot be interpreted as an error rate.
The twelve available affected sets matched exactly. The other twelve
still need a prediction.

Can clarified seven private criteria across Eval 03, 06, 08 and 09. They
concern a numeric reference, the first occurrence of a concept, two
non-applicable formatting cases and three distinctions between a member
and a parameter. All 421 items remain in the draft. The private receipt
preserves the original package and report hashes, the author responses
and the revised hashes. Only expected answers changed. All 154 request
keys across those four packages stayed identical. The 61 available
comparisons in Eval 03 and 06 replayed on the revised seals without a
new provider call. The current private content packet has SHA-256
`73e1f5b3551f81206792c0d8f4a2fdac8517235b8ccb504c663a5a26f849f8af`.

Can reviewed all 213 wording differences and retained the authored criteria
as clarified. The recorded dispositions bind to each exact report and package.
Offline audits found 195 retained answers and 12 matches across Eval 01–06,
with zero unresolved comparisons there. Eval 07 has 18 retentions. Its
17 missing predictions remain unresolved. The other five evaluations
still need all 203 predictions. No disposition was recorded for a missing
prediction or an agreed item. A resumed Eval 07 report will need its
dispositions checked against the new report fingerprint.

## Supplemental verification and corrections — 15 December 2026

Two high-effort Gemini responses and 218 in-session checks brought coverage
to 445/445 questions. These checks supplement the original 225 Astra
responses. Reviewers in the session shared context within each packet.
The formal flagship verification remains open.

The author approved three corrections after checking the source documents.
The current record contains 213 retained criteria, three corrections, and
23 matching affected sets. The remaining 205 wording comparisons and one
affected set await author review. See the [current checkpoint](../../COMPLETION_STATUS.md)
for the distinction between response coverage and launch readiness.
