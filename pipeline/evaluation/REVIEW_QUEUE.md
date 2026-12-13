# Legal source and evaluation review

The recovered corpus contains machine-extracted material. A retrieval match or a model-generated explanation is not legal verification. A qualified reviewer must compare each article with its original document, version, page, applicable amendments and current legal status before recording a review. Do not mark an article verified merely because it is returned by search or matches a benchmark label.

Generate a read-only queue of unverified records, with OCR and low-confidence extractions first:

```powershell
python -m pipeline.review_queue --db C:\Users\hesha\LAW\data\lawsimply-working-recovery.db --limit 50
```

The queue includes the document URL, version ID, file hash, extraction method, confidence and page range. Missing page references or confidence remain unknown. Ranking is only an extraction-triage heuristic; it is not a finding that a record is legally important or wrong. The command never changes the database.

## Evaluation items requiring legal and factual review

- `cf_sick_days` in `repair_set_c_verify.jsonl`: the supplied context describes illness and a medical report but does not state the user's employment or employment sector. Its label assumes the Labour Law. Ask for the missing context rather than treating that label as proof.
- `cf_drunk_repeat` in the same set: the context describes an intoxicated person causing trouble in the street. At least one OCR passage matching the broad label's words concerns serving alcohol, a different factual situation. A professional must determine the appropriate source and label; keyword overlap is insufficient.

These cases were inspected during development and are not an independent held-out evaluation for this change. Preserve their original labels until reviewed; report both the limitations and actual evaluation results.
