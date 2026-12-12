# Reviewing retrieval results

Review packets are an offline aid for a qualified human reviewer. They do not verify articles, change the database, establish that a law is current, or transfer records to the assistant. Treat extracted text and source URLs as unverified until checked against authoritative originals. Do not place personal or confidential user questions in shared packets.

Create a packet from a stable, closed working database copy:

```powershell
py -3 -m pipeline.prepare_retrieval_review --cases pipeline/evaluation/diagnostic_unreviewed.jsonl --db data/lawsimply-working-recovery.db --output data/evaluation/review-packet.jsonl
```

Each JSONL row contains the question, retrieved candidates, original extracted text, article and document version identifiers, source URL, and verification status. The reviewer must set each candidate's `relevance` to `true` or `false`, fill `reviewer` and a timezone-aware ISO `reviewed_at`, and set `reviewed` to `true`. Set `no_evidence` to `false` when at least one candidate is relevant. Set it to `true` only after an independent review supports absence of relevant evidence across the corpus, with the scope and reasoning in `review_note`; merely seeing no returned results is not enough. If the review is incomplete, leave the case unreviewed.

Convert only completed cases (copy the reviewed lines into a separate JSONL file first):

```powershell
py -3 -m pipeline.convert_retrieval_review --input data/evaluation/reviewed-packet.jsonl --output data/evaluation/reviewed-cases.jsonl
py -3 -m pipeline.evaluate_retrieval --cases data/evaluation/reviewed-cases.jsonl --corpus main --db data/lawsimply-working-recovery.db --output data/evaluation/reviewed-results.json
```

The converter requires explicit judgments and reviewer details. The evaluator checks that the database file SHA-256 matches the packet. Use an unchanged database snapshot with no active SQLite WAL; the hash alone does not identify uncheckpointed WAL data. The packet contains candidates from one retrieval run, so relevant articles outside that pool are not labeled. Recall computed from these judgments is **pool-limited**, not comprehensive corpus recall. Use independent searches and multiple retrieval systems to assemble a sufficiently broad judgment pool before interpreting results. Relevance judgments are not legal-source verification and must not be used as such.
