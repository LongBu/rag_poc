# RAG proof of concept status and history

## Current status — December 1, 2026

The Azure deployment has been torn down. The `private-azure-chat` resource group
is absent, and the app, Search and model Terraform states contain no managed
resources. The owner also deleted the GHCR package. No part of the POC is
currently deployed in Azure, and the container image is no longer published in
GHCR. The retained application code, approved corpus and evaluation records are
repository/local assets, not running cloud resources.

The dated sections below record evaluations and deployments as they stood at
those times. References to active resources, receipts, occupied index slots or
planned redeployment are historical. A future deployment will need a new Search
service/index and receipt, plus a rebuilt and republished image.

## Historical status — November 23 (fresh held-out evaluation)

The fresh, balanced set `heldout-20261123-v3` was frozen against corpus
`1c4b2baccdf39990301e2fba16b1d7f3a1c62b70c1ca29dd29519d96c30ac25c` before
the live run. It contains ten randomly selected application passages and ten
Microsoft Learn passages, sampled with seed `979111615838` from eligible
populations of 11 and 51 chunks. All 35 currently eligible passage IDs selected
by the two potentially exposed sets were excluded. The private frozen set is
`backend/artifacts/heldout-20261123-v3.json` (SHA-256
`9d6db6d2c05a510d99bdea21e404ff0586c6bb44d077a14410143edd73a01f6e`). Its
sampling provenance and quotes passed the evaluator's frozen-set validation.

Before evaluation, read-only Azure checks confirmed that active revision
`private-azure-chat--0000004` reports the same corpus/model fingerprints and
Search index as the current receipt. Its active image digest is
`sha256:150939028ad73707aae1af1de8f952e3acb5df4b665439e368545ffa12174f6e`;
the app's `/ready` returned HTTP 200. The Search service is Free tier in Central
US. The bounded live run completed all 50 cases using local Azure CLI credentials
and the explicitly supplied matching receipt.

Results: curated expected-passage retrieval **20/20**; held-out expected-passage
recall@4 **19/20 (95%)**; explicit negative abstention **10/10**. The app
generated cited answers for 20/20 curated positives and 19/20 held-out
positives; the remaining held-out answer (`heldout-v3-17`) abstained. I reviewed
all 39 generated positive answers against their actual cited passages: **39/39
had support for every substantive claim**, with no unsupported-claim cases.
The negative answers all used the exact abstention with no citations. Token totals
were 812 embedding, 80,496 chat input, and 2,686 chat output. Private result and
hash-bound review artifacts are `backend/artifacts/rag-full-20261123-v3.json`
and `backend/artifacts/rag-full-20261123-v3-reviews.json`.

The four agreed quality gates pass. The frozen held-out set also exposed two
limitations. `heldout-v3-04` did not retrieve its expected Terraform passage,
although its generated answer was supported by a different cited application
source. `heldout-v3-17` asked which property contains returned documents, but its
expected quote (`"value": [`) occurs in the sampled hybrid-query request as a
vector input, not as a response field; the answer abstained on the retrieved
evidence. Keep the frozen score unchanged and do not tune or rerun this exposed
set. The scorer reports the agreed quality gates separately from staging and
activation; the positive abstention is reported but does not fail those gates.
Offline scoring of this result and its hash-bound reviews now reports
`quality_targets_met: true` and `live_acceptance: true`. The evaluator no longer
adds a positive-answer requirement beyond the four agreed quality gates.

Task 6.4's live checks and four quality gates are complete. The current index was
staged in the approved third slot, checked for manifest/count/query visibility,
and selected by the app; upload used 558 embedding tokens for two changed
chunks. Known-index reads and denied writes through the app identity, capacity,
and rollback rehearsal are recorded below. A *new* staging generation for future
corpus changes would need slot cleanup: active
`corpus-1c4b2baccdf39990-1795460941`, rollback
`corpus-1ed73bc3bfd57e41-1795459129`, and vector-only baseline
`corpus-988cb55651e6a6f5-1795455616` occupy all three Free slots. No index was
deleted. Azure resources are active and may incur charges.

## Earlier status — November 23 (retrieval-focused snapshot fix)

The indexed `app-rag` document now opens with a concise answer-generation
explanation and no deployment-status block. Its first passage describes the
current-question embedding, hybrid BM25/exhaustive-vector retrieval, top-four
evidence, fingerprint filtering, 8,000-character evidence limit, citations and
abstention. The approved corpus has 159 chunks and hash
`1c4b2baccdf39990301e2fba16b1d7f3a1c62b70c1ca29dd29519d96c30ac25c`.

Staging used the explicitly approved third Search slot and 558 embedding tokens
for two changed chunks. A single grounded backend check for “How does this app
generate an answer from its approved documents?” returned a cited answer from
“How answers are generated” and “Independent questions” (12 embedding, 1,585
chat input and 142 output tokens). This check used local Azure CLI credentials;
it did not exercise browser authentication. The image passed container smoke,
all-layer review and anonymous pull, then deployed successfully as one in-place
app change with no resources created or destroyed. Revision
`private-azure-chat--0000002` is Healthy; `/` and `/ready` return HTTP 200. Both
previous indexes and images remain available. All three Search index slots are
occupied; do not stage another generation without reviewing retention/cleanup.

No held-out questions were run. Task 6.4 and full answer-quality acceptance
remain open. Azure resources are active and may incur charges.

## Earlier status — development evaluation before held-out run (November 23)

The bounded live development run used only the 20 curated positive cases and
10 negative cases against the current deployment and corpus fingerprint. All
20 curated cases retrieved expected evidence; all 10 negatives returned the
exact explicit abstention with no citations. I reviewed every cited passage for
the 20 generated positive answers; each substantive claim was supported, and
there were no positive abstentions. Hash-bound private result and review
artifacts are retained under `backend/artifacts/`. Usage was 429 embedding,
49,364 chat input, and 1,397 output tokens.

The normal evaluator preflight could not run because the checked-in frozen case
file is bound to the prior corpus hash. To avoid changing that file or touching
held-out questions, the same live-run path was invoked with only the 30
development cases, after verifying their expected passages against the current
corpus. No held-out case was read for inference or queried. This development
pass does not complete task 6.4 or establish full acceptance: fresh held-out
evaluation and claim-support review remain open. Operational check results and
the Free-tier staging limit are recorded below. Azure resources may incur
charges.

## Operational checks — November 23

The active Search Free service is in Central US. Entra RBAC statistics report
3/3 indexes in use and 10,641,951/52,428,800 storage bytes. The three deployed
indexes contain 160, 160 and 158 documents (159, 159 and 157 corpus chunks plus
their manifests). Vector index usage is zero because the indexes use exhaustive
KNN. No index was deleted.

The Container App's user-assigned identity has only Search Index Data Reader at
the Search service scope. From the running app, the identity read a manifest
and chunk from the configured active index and a manifest and chunk from a
known inactive index; a write to that inactive index returned HTTP 403. The
active `/ready` endpoint returned HTTP 200.

Rollback was rehearsed using the retained image
`sha256:3ab1f82ac2eed166c1d3a7662148fccaf9247de8c3329e02c53c236246f58c9e` and
its matching format-4 receipt/index (`corpus-1ed73bc3bfd57e41-1795459129`). Its
`/ready` returned HTTP 200. The app was restored to image
`sha256:150939028ad73707aae1af1de8f952e3acb5df4b665439e368545ffa12174f6e`,
receipt/index `corpus-1c4b2baccdf39990-1795460941`, and `/ready` again returned
HTTP 200. The restored revision is `private-azure-chat--0000004`, serving 100%
of traffic. No Search index or document was changed by the rehearsal.

A further staging upload/activation cannot be exercised without slot cleanup.
The currently selected generation's receipt, manifest, document count and query
visibility were verified during the completed staging and activation.

## Earlier status — November 23 (first snapshot refresh)

The approved `app-rag` snapshot now describes the deployed hybrid BM25 +
exhaustive-vector RRF retrieval rather than the earlier vector-only flow. Its
matching corpus has 159 chunks in Search index
`corpus-1ed73bc3bfd57e41-1795459129`; the refreshed image is pinned by digest in
the app configuration. Publication reused the existing vector cache and used
1,749 embedding tokens for seven changed chunks. The previous index and image
remain available for rollback.

The new public image passed the container smoke check, all-layer review, and an
anonymous pull. The app-only Terraform apply changed one resource and destroyed
none. The running app's `/`, `/config.json`, and `/ready` endpoints return HTTP
200. This confirms deployment and readiness, not answer quality. No held-out
questions were rerun; full acceptance remains unproven. Resources remain active
and can incur charges.

## Earlier status — November 23 (before snapshot refresh)

The proof-of-concept stack has been redeployed in East US 2 and Central US.
The model deployment and $5 monthly budget alert are active; the alert is not a
spending cap. Azure AI Search is Free tier in Central US. The Container Apps
environment and app are deployed, and the app revision is Running with
`/ready` returning HTTP 200.

The reviewed corpus was ingested as 157 chunks into a new staged Search index.
The retained embedding cache matched the deployed model configuration, so
ingestion reported zero embedding tokens. A 32-token-capped model connectivity
probe succeeded (24 input and 18 output tokens).

The `linux/amd64` image passed the isolated container smoke test and a review of
all image layers, then was published as a public GHCR package and pinned by
digest in Terraform. An anonymous pull of that exact digest succeeded. The
live negative-authentication check returned HTTP 401 for all eight invalid
credential cases without invoking the model.

The owner completed a successful live browser interaction through the deployed
SPA. The independent prompt “How does this app generate an answer from its
approved documents?” returned a cited answer describing vector retrieval,
fingerprint filtering, evidence limits, and independent per-request generation,
with citations to the application RAG and independent-question source sections.
This verifies one live grounded interaction. Azure CLI itself cannot mint a
token for this custom API because Microsoft Azure CLI is not registered for the
app's delegated `query` scope; the browser SPA's registered client was used.
No held-out cases were rerun. Full quality acceptance remains unproven; the app
is deployed for the owner's POC demonstration.

Azure resources are currently active and can continue to incur charges. The
monthly budget alert does not stop spending. Do not tune against the previously
exposed held-out set.

## Prior status — November 20

## Current status — November 20

The model and Search infrastructure were redeployed on November 20 and torn
down again the same day at the owner's request. Final Azure readback confirmed
the project resource group is gone. The Container App was never deployed and no
image was published. Deleting Search removed its index; the reviewed corpus,
embedding cache, receipt, and evaluation evidence remain in private local
storage for the planned redeployment next week.

Before teardown, the approved corpus was indexed in format 4 with 157 chunks.
An initial retrieval-only check passed 20/20 curated questions; that check ran
no answer generation and touched no held-out cases.

The development-only answer evaluation also completed November 20: curated
retrieval passed 20/20, all 20 positive questions received cited answers, and
negative abstention passed 10/10. Review of all 20 cited answers found no
unsupported substantive claims; the offline scorer reports no pending or failed
claim reviews. The owner independently reviewed these answers and approved
proceeding. No held-out cases were queried in this development-only run. Private
hash-bound result and review artifacts are retained locally. Reported usage was 46,312 chat input
tokens, 1,547 output tokens and 429 embedding tokens.

A fresh held-out set, `heldout-20261120-v2`, was frozen privately against the
same corpus before evaluation. It contains 10 randomly sampled application
passages and 10 Learn passages, excluding support sections from development and
exposed held-out sets. Sampling used seed `202611202131` from eligible
populations of 24 application and 61 Learn chunks. The cases hash is
`73bef1fd31b4f0220660d0e2937a7c4f850f9c4685906761c83e3a3cff8d5a19`.

The bounded live evaluation completed on November 20. Retrieval evidence passed
20/20 curated, 19/20 held-out (95%), and 10/10 negative cases. The three
positive-generation abstentions were `curated-17`, `heldout-v2-07`, and
`heldout-v2-15`. Claim-support review of generated answers remains pending; the
private review sheet is `backend/artifacts/rag-full-evaluation-review-v2.md`.
These retrieval metrics do not establish answer grounding, so live acceptance
remains false until every substantive claim and positive abstention is reviewed.

A targeted development replay of `curated-17` reused its frozen retrieved
passages and now returns a cited answer advising tokenization checks. The
generation instruction now explicitly asks the model to check every supplied
passage for direct support, ignore irrelevant passages when one answers the
question, and format citations as `[n]`. The original 50-case artifact remains
unchanged. The exposed held-out `heldout-v2-07` was not rerun; the prompt change
is general, but its post-change response is unverified. The one targeted chat
call was billable.

A subsequent live development-only run covered all 20 curated and 10 negative
cases. Curated retrieval passed 20/20, all 20 answers included citations, and
negative abstention passed 10/10. No held-out case was queried. The current
answer hashes still need claim-support review; see the private
`backend/artifacts/rag-development-prompt-fix-review-v2.md` and result JSON.
The 30-case run was billable.

The backend suite passed after reconciling four stale evaluator/RAG test
expectations and covering the evaluator's CLI validation paths: 461 tests
passed with 100% coverage.

The Container App remains undeployed, no image was published, and the staged
index is not selected by app configuration. Full acceptance remains unproven
pending claim-support review. Do not tune against the newly evaluated held-out
set.

The owner plans a proof-of-concept redeployment next week to demonstrate the
RAG-to-LLM interaction. This is a work plan, not an automatic scheduled
deployment or reminder. The Container App is part of that demo deployment;
quality acceptance remains unproven and should be described accurately.

## Follow-up work

1. The absolute RRF cutoff was removed and retrieval returns the top four fused
   results. Attribution-only Learn passages are excluded from chunks while
   snapshots and license notices remain unchanged.
2. Development fixes and checks are complete: the two prior positive abstentions
   now have cited answers, and the prior unsupported claim is no longer present.
   The owner independently reviewed the latest 20 answers. The fresh held-out set
   has been evaluated; its 19/20 retrieval score meets the 90% threshold, but
   two observed positive abstentions lacked citations despite direct evidence;
   one of them (`curated-17`) now passes a targeted development replay. The
   other (`heldout-v2-07`) is not rerun because it is exposed. Claim review
   remains outstanding. Never tune against either exposed or newly evaluated
   held-out results. Gates remain
   curated 100%, held-out at least 90%, negatives 100%, and every substantive
   claim supported.

## Redeployment checklist (as of November 20)

- Retain ignored private Terraform inputs, states/backups, corpus snapshots,
  embedding caches, evaluation results and receipts. Old receipts are historical
  records and must not be used to activate a recreated service.
- Completed November 20: apply the reviewed model plan in East US 2 and Search
  Free plan in Central US. Both applied with only the planned creates.
- Completed November 20: recreate a single inactive Search index from the
  reviewed corpus, reusing matching cached embeddings; verify upload, manifest,
  counts, receipt and live curated retrieval. The earlier three experiment
  indexes were deleted at teardown; their local evaluation evidence remains.
- Next week: redeploy the model and Search, rebuild the index from retained
  corpus/cache data, publish the app image, and deploy the Container App for the
  proof-of-concept interaction demo. Keep the unproven acceptance status clear.
- Reconcile delayed Azure charges separately; teardown does not erase usage.

## Completed teardown — November 18

Reviewed fresh destroy plans and applied Search first, then model. Search removed
three managed resources (service including all indexes, and two ingestion roles).
Model removed six (two deployments, account, developer role, budget, and group).
The app root already had no managed resources. Azure readback confirms the
project resource group no longer exists; all three Terraform states contain zero
managed resources. No Container App was deployed and no image was published.

Owner-only state/input backups, live inventory, plan/apply logs and verification
are retained under ignored `backend/artifacts/teardown-*` directories. Corpus,
caches and failed evaluation evidence remain local. No retrieval or grounding
implementation was changed by this teardown.

## Completed teardown — November 20

Search was destroyed first (service and two ingestion role assignments), then
the model root (two deployments, account, budget, developer role, and resource
group). The app Terraform state had no managed resources. Azure readback
confirmed the project resource group was deleted; all three Terraform states
are retained locally and contain no managed resources. The Search index and
staged data were removed with the service. The owner plans to redeploy the model
and Search RAG resources and deploy the Container App next week to demonstrate
the RAG-to-LLM interaction. No automatic deployment is scheduled.

## Completed teardown — December 1

The owner requested teardown of the deployed project. The Container App,
Container Apps environment, runtime identity and RBAC were removed, followed by
the Free Search service, OpenAI deployments/account, budget and dedicated
resource group. Azure confirmed the resource group absent, and all three
Terraform states were reconciled to zero managed resources. The GHCR package
was subsequently deleted by the owner. Terraform state/input backups and the
source repository remain local; no Azure project resources remain deployed.
