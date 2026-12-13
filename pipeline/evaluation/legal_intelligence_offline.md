# Legal intelligence: offline evaluation (no model call)

Every number here comes from `run_matching_eval.py` run offline. The model is a stand-in that always abstains, and no
Groq or other LLM call was made. These numbers measure classification, retrieval and the decisions taken before the
model: missing law, asking for facts, and which follow-up questions to ask. They say nothing about the quality of a live
answer.

Columns:
- **Domains**: every expected legal domain was found.
- **Evidence**: an expected article reached the model.
- **Decision**: a missing-law case stopped with a missing-law notice, an answerable case reached the model with evidence,
  and a vague question asked for the facts.
- **Follow-ups**: a follow-up question was asked exactly when one was expected.

## Test sets

| Set | Questions | Role |
|---|---|---|
| `independent_set.jsonl` | 24 | Written and frozen before this round of changes, then used to find what to fix (development). |
| `independent_set_2.jsonl` | 20 | Written and frozen before any run, and used only as the final test. Its first run is the independent result. |
| `matching_scenarios.jsonl` | 32 | Tuned in the previous round. Regression only. |
| `matching_heldout.jsonl` | 12 | Held out in the previous round. Its three failures were the known cases fixed here, so it is no longer independent. |

## Results

| Set | Code | Domains | Evidence | Decision | Follow-ups |
|---|---|---|---|---|---|
| Set 2 (final test) | before (047dc1b) | 16/20 | 10/15 | 16/20 | 16/20 |
| **Set 2 (final test)** | **new code, first run (independent result)** | **18/20** | **13/15** | **18/20** | **16/20** |
| Set 2 | after fixing what that run found (no longer independent) | 20/20 | 15/15 | 20/20 | 18/20 |
| Set 1 (development) | before | 21/24 | 15/19 | 20/23 | 18/24 |
| Set 1 (development) | after | 24/24 | 18/19 | 23/23 | 23/24 |
| Tuned scenarios | before → after | 32/32 → 32/32 | 25/25 → 25/25 | 32/32 → 32/32 | 32/32 → 32/32 |
| Earlier held-out | before → after | 9/12 → 11/12 | 8/10 → 10/10 | 11/12 → 12/12 | 11/12 → 11/12 |

The first run of set 2 failed on these questions:
- «الجامعة فصلتني فصل نهائي…» was sent to the Civil Code. A dialect restatement added «حقوقي», which was read as an
  ownership claim. This was a wrong-law answer risk.
- «مغني استعمل لحن أغنيتي» was not recognised as copyright, which is missing law.
- «الشك اللي اخدتو طلع راجع» was not recognised as a cheque question.
- «شاركت مع صاحبي بمسابقة وربحنا» did not trigger the team-share question.
- Three questions got the wrong follow-up decision.

The first four were fixed after that run. Two follow-up decisions are still open on set 2: a commissioned app, and an
oral design agreement.

## Mock-model tests (deterministic, `test_matching.MockModelTests`)

These tests check the validation pipeline and its fallbacks only, not a live model:
- A claim that restates the cited article is kept, and the diagnosis is `answered`.
- When the model abstains although the governing articles were found, the diagnosis is `model_abstained`. The response
  then carries the governing passages, each quoted verbatim from its article (checked as substrings).
- A claim that adds a lawsuit and «خلال شهر» to an article that sets «ستة أشهر» is dropped, and the diagnosis is
  `validation_rejected`.

## Performance (offline, 112 questions from all sets, warm cache, stand-in model)

| Code | Median | p90 | Max | Multi-domain investigation (median) |
|---|---|---|---|---|
| before | 139 ms | 357 ms | 726 ms | 178 ms |
| after | 136 ms | 365 ms | 546 ms | 181 ms |

Fact and domain extraction takes about 1.2 ms per question.

## Still needs a live Groq run

- Whether the model now answers the three questions it refused although the evidence existed (the university prize
  share, the company scholarship refund, the annual-leave days). Offline, the right articles now reach the model, and
  if the model still abstains the user sees the governing passages.
- Whether the new checks (period in words, procedures) drop correct claims in real answers. Only stand-in answers have
  been checked.
- Answer correctness and citation correctness on both independent sets.
