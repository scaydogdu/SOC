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
