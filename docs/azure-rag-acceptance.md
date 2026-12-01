# Live RAG assessment — November 18, 2026

**Subsequent status:** owner-authorized teardown completed November 18 and model
plus Search infrastructure was redeployed November 20. The reviewed corpus is
now in a new inactive format-4 index. Development-only answer evaluation passed
curated retrieval 20/20 and negative abstention 10/10, with cited answers for all
20 positive cases. Assistant review of every cited answer found no unsupported
substantive claims, and the owner independently reviewed the answers before
approving the next step. A new 10-application/10-Learn held-out set is frozen
privately, then evaluated before any tuning. Retrieval evidence passed 20/20
curated, 19/20 fresh held-out (95%), and 10/10 negative cases. Three positive
answers abstained (`curated-17`, `heldout-v2-07`, `heldout-v2-15`); semantic
claim-support review for this full run is pending. The private answer/evidence
review sheet is retained under ignored `backend/artifacts/`. The exposed
held-out cases were not rerun. The assessment below records
the original failed run and remains unchanged. See the [resume record](azure-rag-resume.md)
for current resource, index and evaluation status.

After that full run, the generation instruction was clarified to require direct
passage checks and exact square-bracket citation markers. A targeted development
replay of `curated-17` using its existing retrieved passages now produces a
cited answer. This does not replace or rewrite the full-run artifact. The
exposed `heldout-v2-07` was not rerun; its post-change answer remains unverified.

A separate live development-only run then passed curated retrieval 20/20 and
negative abstention 10/10; all 20 curated answers had citations. It did not
query held-out cases, and all 20 new answer hashes still require claim-support
review. The private review sheet and result are in ignored `backend/artifacts/`.

The backend suite was also rerun: 418/422 passed, with four failures and 94.14%
coverage against the required 100%. Three evaluator tests still assert the old
live result shape; one RAG test expects a prefix the response normalizer strips.
The suite is not currently green.

**Acceptance failed. Do not activate the application.** The frozen corpus,
questions and RRF cutoff were preserved. Three Search experiment indexes and the
model resources exist; the Container App is not deployed and no image was published.

| Gate | Measured result | Required |
| --- | --- | --- |
| Curated supporting-passage recall@4 after filtering | 20/20 | 20/20 |
| First held-out supporting-passage recall@4 | 10/20 | At least 18/20 |
| Explicit negative-answer abstention | 10/10 | 10/10 |
| Substantive answers fully supported by cited evidence | 32/36 | Every substantive claim supported |

The last row counts fully supported answers, not individual claims. Codex reviewed
all cited passages semantically and recorded hash-bound notes; this is assistant
review, not independent human sign-off. Citation-marker validation alone is not a
semantic quality check. Four positive questions abstained; they are not negative
successes. No threshold or query-profile changes followed the held-out run.

## Source-support failures

- `heldout-06`: the opening “Yes” contradicts the first part of the question about
  invoking chat with no evidence; the cited passage says zero chat generation.
- `heldout-09`: “no browser login artifacts” overgeneralizes the cited absence of
  hosting/placeholder redirect URLs; bootstrap does create SPA registrations and
  preauthorization.
- `heldout-16`: an embedding definition cites only a provenance/attribution header,
  which contains no supporting definition.
- `heldout-17`: lifecycle/deletion/persistence claims are not established by the
  cited use-case and identity-creation passages.

The frozen app documentation is also stale for the new hybrid query and temporary
three-index comparison. For example, `heldout-10` accurately repeats its cited
old two-generation policy but does not establish current implementation behavior.
Updating the corpus is required before deployment; that is separate from whether
a generated statement is supported by an old source.

## Run integrity and implementation fix

The initial 50-case run hit one local provenance error before chat generation
(`curated-06`). Chunking normalizes paragraph separators; validation incorrectly
required a raw-snapshot substring. Validation now applies the same separator
normalization, with a regression test also rejecting invented continuation text.
The original assessment is retained; only this affected case was manually
re-executed after the fix. Retrieval configuration, evidence expectations and
model instructions did not change. All 426 backend tests pass at exactly 100%
statement/branch coverage.

Ignored owner-only artifacts retain the first held-out result, initial complete
assessment, corrected assessment, actual retrieved evidence and hash-bound review
notes. The public image inputs contain no active receipt. The cutoff remains
0.031513, with 50 vector candidates, content-only keyword ranking and final four
passages. Evaluation case SHA-256 remains
`59e5b4eb45060df36d69a6d3393a4c9e47b5a584457c6f88c67de2cb926e8763`.

Reported corrected-run usage is 39,455 chat input, 3,001 chat output and 690
embedding tokens. At the newly verified retail rates, reported chat usage has an
uncached-input upper estimate of USD 0.015866, excluding taxes/transfer. This is
not an invoice; the initial failed local check had an additional embedding whose
usage was not returned by the failed call. The first held-out retrieval separately
used 261 embedding tokens. Median measured per-case function latency was 2.287 s;
nearest-rank p95 was 3.161 s. These are local developer-identity function timings,
not browser/Container App/managed-identity measurements.

Chat capacity was raised from 10 to 100 quota units for the bounded run; the
pinned GlobalStandard model/version and per-token pricing are unchanged. Only
one chat call per evaluated case was allowed, with 512 completion tokens and no
automatic retries. API rates are documented in [costs](azure-costs.md).

## Remaining work

Preserve all results and do not tune against exposed or newly evaluated held-out
questions. The fresh `heldout-20261120-v2` retrieval result meets the 90% gate;
the original comparison cases remain immutable. Review substantive generated
claims and positive abstentions using the private review sheet before considering
any activation. The Container App remains undeployed and no image was published.
Prepare/review current application-source snapshots before indexing them; do not
silently modify frozen expected evidence to fit changed behavior. Runtime identity
wiring, browser acceptance, rollback and actual hosted-cost reconciliation remain
unperformed. Live acceptance task 6.4 stays open.

Final local image build, network-isolated HTTP smoke and all-layer/config/history
review passed after the provenance fix. Reviewed digest:
`sha256:3cabd77acfc6e7dd9884aed48cebb4fe0b0b3bf4fc6e009cf4210cc55b0b21fb`.
The review covered 13 layers and 13,668 files. Assessment data, candidate snapshots
and private evaluation receipts are excluded from the image. No image was published.
