# Frozen evaluation cases

`cases.json` is frozen against the approved corpus hash before any live tuning.
The original sampling corpus contains 15 documents and 167 format-1 chunks; 139 chunks have at least 35
words and are not next-step/see-also sections or reference provenance headers.
Twenty curated questions were chosen after observing these sizes. Python
`random.Random(20261117).sample(population, 20)` samples eligible chunks uniformly,
so longer documents receive weight proportional to their eligible chunk counts.
The file records the ordered population, seed and selection. Questions are
self-contained and their expected document, section and supporting quotation
are verified against the approved snapshots.

Separate sets contain 20 independently worded held-out positive questions
(10 application, 10 Azure concepts) and 10 unsupported negative questions
(5 application, 5 Azure concepts). Keep held-out questions out of development and
prompt tuning. The current hybrid runtime has no absolute RRF score cutoff; RRF
scores rank candidates and do not measure evidence sufficiency.

Acceptance requires 20/20 curated retrieval, at least 18/20 held-out retrieval
among the top four results, 10/10 explicit negative abstentions, and human
verification that every substantive answer claim is supported by its cited
passage. A matching document alone is insufficient: the expected supporting
passage must be retrieved. Positive abstentions are reported, but do not fail
these four gates when retrieval and claim-support requirements pass. Missing,
stale or failed human reviews prevent acceptance.

Inspect without network calls from the repository root:

```sh
PYTHONPATH=backend/src backend/.venv/bin/python -m bedrock_chat.evaluate
```

Only after separately approving resources and billable inference, configure the
settings in `docs/azure-rag.md`, use developer CLI credentials and run:

```sh
PYTHONPATH=backend/src backend/.venv/bin/python -m bedrock_chat.evaluate --live --output backend/artifacts/evaluation-live.json
```

This bounded 50-case run performs 100 query embeddings, up to 50 chat calls,
and Search queries, with no automatic retries. It records latency and separate
embedding/chat usage in a private artifact. It does not approve its own answers.
Review each answer and its actual cited passages; write a private JSON array
of objects with `id`, the recorded `answer_hash`, and
`all_substantive_claims_supported` (a boolean). Then score offline:

```sh
PYTHONPATH=backend/src backend/.venv/bin/python -m bedrock_chat.evaluate --results backend/artifacts/evaluation-live.json --reviews backend/artifacts/claim-reviews.json
```

Read `live_acceptance` and all reported numerators/denominators. The first live
held-out assessment scored 10/20; preserve that result and do not retune against
those exposed questions. A replacement set was frozen privately on November 20,
2026 as `heldout-20261120-v2` (10 application and 10 Learn questions), sampled
with seed `202611202131` from eligible populations of 24 and 61 passages, bound
to the same corpus and excluded from development support sections. It has not been
evaluated. Its SHA-256 over the frozen cases is
`73bef1fd31b4f0220660d0e2937a7c4f850f9c4685906761c83e3a3cff8d5a19`.

After the frozen retrieval profile is confirmed, use the explicit private set
for the bounded full run:

```sh
PYTHONPATH=backend/src backend/.venv/bin/python -m bedrock_chat.evaluate \
  --live --heldout-file backend/artifacts/heldout-20261120-v2.json \
  --output backend/artifacts/evaluation-heldout-v2.json
```

Offline inspection validates its corpus fingerprint, sampling provenance,
source balance, exact passage support and separation from old cases without
querying Azure. Pass the same `--heldout-file` when scoring its result artifact;
the evaluator rejects a mismatched or omitted held-out set. Synthetic tests
verify control flow and scoring, not semantic quality.

For a bounded curated-only diagnostic, add `--curated-only` to the explicit
`--live` command and use a new output path. This runs only the 20 curated
questions (40 embeddings, up to 20 chat calls); it never queries held-out cases
and cannot report live acceptance. It does not calibrate a retrieval cutoff.

Chunk format 2 removes heading-only entries and produces 163 passages. Historical
sampling is reproduced with format 1; expected evidence is checked against the
current chunks. Questions, quotations, seed, selected IDs and eligible population
remain byte-for-byte unchanged. An earlier vector-only experiment used an RRF
cutoff of 0.031513; the current hybrid runtime has no absolute cutoff. The
historical 20/20 curated retrieval result is not full semantic or answer-quality
acceptance. Smaller-passage and context experiments used only curated cases.
