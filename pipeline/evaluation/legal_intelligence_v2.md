# LAW SIMPLY legal intelligence, round 2: audit, changes and offline evaluation

No Groq or other LLM call was made in this round. Every result below is either offline (no model; a stand-in returns an
abstention or quotes a source) or a deterministic test. Live answer quality has **not** been measured in this round.

## 1. Architecture audit (before this round)

The path from question to answer (`intelligence.answer_question`):
1. `situations.detect_area` picks one everyday area from word patterns.
2. If the area's law is missing, the answer stops there. Otherwise, for cross-domain situations (university,
   competition, IP, scholarship, tax), `matching.investigate` searches one query per legal sub-question.
3. Every other question goes to `_retrieve_situation`: one search with the area's fixed vocabulary and one with the
   user's words, interleaved, then filtered by area words.
4. `build_context`, then the model.
5. `sanitize_answer` checks citations, numbers, documents, authorities, grounding, conditions, deadlines in words and
   procedures.
6. Findings, provisions and diagnosis are computed, then the response goes to the frontend.

Weaknesses found:
- **One area, one query.** An everyday question was searched with the area's fixed vocabulary. The rule the person
  actually needed was often missed: the weapon-threat article inside the threats chapter, self-defence inside assault,
  probation inside dismissal, the earnest money rule inside contracts.
- **Words decided the area, not the situation.** «عربون لشقة» went to lease, which is missing law, so it was refused.
  «سرق تلفوني من الجامعة» opened a university investigation.
- **No relations between rules.** There was no notion of an exception, a remedy, or a general rule versus a special
  rule. The Civil Code's defect rule and the consumer law's defect rule were never retrieved together.
- **Lost context.** Follow-ups reused earlier text but not its facts. A new amount did not replace an old one. «العكس»
  was not understood. Several questions in one message were answered as one.
- **Missing law outside the area table.** Medical liability, cybercrime, custody or inheritance phrased without area
  words reached the general search instead of a missing-law answer.
- **Unflagged validation gaps.** Penalties and shares stated in words were not checked. The kept claims carried no
  indication of how closely they follow the text.
- **No ready live suite.** There was no resume, no stop on the daily token cap, and no false-refusal or
  unsupported-claim metrics.

## 2. What was implemented

- **Legal issue layer** (`pipeline/legal_issues.py`, new). 34 legal issues, each linking everyday descriptions to the
  governing rule:
  - Labour: notice, arbitrary dismissal, dismissal without notice, resignation, probation, end of service, wage payment,
    deductions, minimum wage, overtime, leave days, leave waiver, maternity, injury insurance, trainees.
  - Civil: earnest money, contract performance, rescission, hidden defect (Civil Code), defective goods (consumer law),
    a debtor who cannot pay, a cheque without funds.
  - Penal: theft, fraud, threat with a weapon, assault by days of injury, self-defence, the forms of defamation.
  - Missing texts: online offences, custody, inheritance, alimony, medical error, rent increase or eviction.

  Each issue is searched in its own law and counts only when the retrieved article matches the rule. 29 of the 29
  issues with a held text find their article. Relations: remedy, condition, general versus special rule, and exception.
  An exception is added only when the facts point to it, so an assault victim is not shown self-defence.
- **Routing.**
  - An issue the question raises decides the area when the words mislead (earnest → contract, not lease).
  - A specialised regime is never overruled: a civil servant is not answered from the labour law.
  - A missing-law issue is said, never answered from another law.
- **Conversation.**
  - Facts from earlier messages are kept and marked as earlier.
  - A new amount replaces the old one.
  - «طيب وإذا صار العكس؟» adds the reverse issue, for example resignation after a dismissal.
  - Several questions in one message are listed for the model, which is told to answer each.
- **Model instructions.** The issues, their status and their relations are passed to the model. It is told not to
  answer an issue whose governing text is missing, and to state an exception together with its rule.
- **Validation.**
  - New checks: penalties (fine, imprisonment, hard labour) and shares in words (half, double) must be in the cited
    article.
  - Each kept claim is labelled quote, paraphrase, explanation, or inference across articles (`claim_support`).
  - Checked on 175 real claims from earlier live runs, all of which had been kept: all new checks of the last two rounds
    together drop 3. All 3 are genuinely unsupported (a newspaper notice, a lawsuit and a court that the cited articles
    do not mention). This bounds over-aggressiveness on real model output.
- **Optional model understanding** (`LAW_MODEL_UNDERSTANDING=1`, off by default). When no pattern recognises a
  situation, one small call asks the model to pick issues from the catalogue. Only catalogue numbers are accepted, and
  each picked issue is still verified on its article. Tested with stand-ins only.
- **Coverage registry** (`coverage.md`, `coverage.json`). Each law is classed as verified, needs review, partial, or
  historical/replaced, and the missing texts are listed by subject. The registry also shows how many article numbers
  OCR could read.
- **Live suite** (`run_matching_eval.py`):
  - New metrics: false refusals, unsupported-claim rate, claim support mix, whether every part of a multi-question
    message is answered, and latency.
  - A rerun resumes from the output file, and the run stops after two rate-limit errors in a row.
  - `--stand-in` runs the whole path with no model call.
- **Performance.** The issue searches are cached per database, since they do not depend on the user's words.
- **Frontend.**
  - «المسائل القانونية في موقفك» lists each issue with its status, citation, relation and missing text.
  - Each sentence carries a small label: نص المادة / بتصرف / شرح / استنتاج من أكثر من مادة.

## 3. Files

| Status | Files |
|---|---|
| New | `pipeline/legal_issues.py`, `pipeline/tests/test_legal_issues.py`, `pipeline/evaluation/heldout_set_3.jsonl`, `pipeline/evaluation/heldout_set_4.jsonl`, `pipeline/evaluation/results_heldout_3_offline.json`, `pipeline/evaluation/results_heldout_4_first_run.json`, this report |
| Modified | `pipeline/intelligence.py`, `pipeline/matching.py`, `pipeline/coverage.py`, `pipeline/evaluation/run_matching_eval.py`, `pipeline/evaluation/coverage.md`, `pipeline/evaluation/coverage.json`, `src/lib/api.ts`, `src/components/Investigation.tsx`, `src/pages/Assistant.tsx`, `pipeline/evaluation/results_matching_offline.json`, `pipeline/evaluation/results_matching_heldout_offline.json` |

The Judicial Simulation files were not touched.

## 4. Offline evaluation, before (d2d63a0) and after

| Set | Role | Domains fully found | Right article reached the model | Right article in top 5 | Wrong domain | Decision correct | Follow-ups |
|---|---|---|---|---|---|---|---|
| **Set 4 (30)** | **held out, frozen before its first run** | 23 → **24** | 11/22 → **16/22** | 10 → **15** | 0 → 0 | 29 → 29 | 27 → 27 |
| Set 3 (40) | written before the changes, then used to build the issues | 31 → 37 | 17/26 → 26/26 | 17 → 26 | 2 → 0 | 38 → 39 | 30 → 33 |
| Set 1 (24) | development | 24 → 24 | 18/19 → 18/19 | 18 → 18 | 0 → 0 | 23 → 23 | 23 → 23 |
| Set 2 (20) | tuned last round | 20 → 20 | 15/15 → 15/15 | 14 → 14 | 0 → 0 | 20 → 20 | 18 → 18 |
| Tuned scenarios (32) | regression | 32 → 32 | 25/25 → 25/25 | 24 → 25 | 0 → 0 | 32 → 32 | 32 → 32 |
| Earlier held-out (12) | regression | 11 → 11 | 10/10 → 10/10 | 10 → 10 | 0 → 0 | 12 → 12 | 11 → 11 |

Set 4 is the honest measure of generalisation: 5 more expected articles reach the model out of 22. Its first run also
shows the limit of word patterns. These failed:
- «طلع علي سكين وقلي رح أذبحك»: a threat with no word for threat.
- «لازم أعطيهم خبر قبل قديش؟»: a notice period, asked without naming notice.
- «بشغلونا يوم الجمعة»: overtime, asked without naming overtime.
- «وقعت عن السقالة»: found as a work injury, but the expected article did not reach the model.
- «مشروع وهمي وهرب بالمصاري»: fraud, misread as intellectual property and debt.
- «اخترعت جهاز… الشركة بتقول إله»: an employee's invention, where the expected article did not reach the model.
- «صممتلهم هوية بصرية»: unpaid design work, where the expected article did not reach the model.
- «دافعت عن أخوي»: self-defence, misread as theft and work injury.

These were not tuned after the run. Optional model understanding is the planned remedy, and it needs a live check.

The 24 everyday regression questions (situations and targeted cases) still reach the same laws: 19/24 before and after.
The 5 that miss do so in both versions.

## 5. Tests

- Without the real database: 243 tests run and pass; 18 are skipped because they need it.
- With it: 243 run; 239 pass, 1 fails and 3 are skipped. The failure is
  `test_rag.RealCorpusRecallTests.test_judged_set_recall` (recall@10 0.879 against a 0.9 target), which fails the same
  way on the code before these changes.
- Frontend: `tsc` passes and `npm run build` succeeds.

## 6. Performance (offline, 182 questions, warm, stand-in model)

| | Median | p90 | Max | Retrieval median |
|---|---|---|---|---|
| before | 265 ms | 812 ms | 1343 ms | 296 ms |
| after | 244 ms | 704 ms | 1259 ms | 263 ms |

The figures vary with machine load from run to run; both versions were measured back to back.

## 7. Remaining limits

- Understanding is still word patterns. Descriptions with none of the expected words are missed; set 4 shows which.
  `LAW_MODEL_UNDERSTANDING=1` is built to close this gap and must be measured live.
- No article is verified by a person, and 4,466 of 5,106 article numbers are lost to OCR. Citations name an article
  by law and position.
- Nine texts the assistant needs are missing:
  - higher education and university laws;
  - university rules;
  - scholarship rules;
  - copyright;
  - personal status;
  - landlord-tenant;
  - cybercrime;
  - medical liability.

  They were not added: the main official register (lob.gov.jo) refuses automated access, and no unofficial copy was
  substituted. Adding them needs an official PDF from the user or a source we are allowed to crawl.
- Expected answers in every set were written by the developer from the article texts, not reviewed by a lawyer.

## 8. Live Groq evaluation plan (ready to run)

```
LAW_ENV_FILE=scripts/.env PACE=30 SCENARIOS=heldout_set_4.jsonl py -3 pipeline/evaluation/run_matching_eval.py . live_set4.json --live
LAW_ENV_FILE=scripts/.env PACE=30 SCENARIOS=heldout_set_3.jsonl py -3 pipeline/evaluation/run_matching_eval.py . live_set3.json --live
LAW_MODEL_UNDERSTANDING=1 ... (same, set 4) to measure model understanding
```

- About 2,500–3,500 tokens per question, so 70 questions use roughly 200k tokens, which is one model's daily cap. Run
  one set per model-day.
- A rerun resumes where the last one stopped.
- Check these first: the 3 earlier refusals (university prize share, company scholarship refund, annual-leave days);
  false refusals; the unsupported-claim rate; whether each part of a multi-question message is answered.

## 9. Verified versus not verified

| Verified offline | Needs a live model or a lawyer |
|---|---|
| Classification, routing, missing-law decisions, follow-up decisions | Whether answers are correct and useful |
| Which articles reach the model | Whether the model uses the issues and relations it is given |
| Validation checks on stand-in and past real claims | The false-refusal and unsupported-claim rates on new answers |
| Latency without the model | Model understanding of situations no pattern recognises |
| | The expected answers themselves (lawyer review) |
