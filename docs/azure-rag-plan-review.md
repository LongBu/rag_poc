# RAG infrastructure plan review — November 18, 2026

Saved plans are ready for review. Neither has been applied. Existing model and
app Terraform states contain no managed resources following the earlier teardown.
Private input files and binary plans remain ignored and owner-readable locally.
No subscription IDs, tenant IDs, email addresses or credentials are copied here.

## Proposed first deployment

| Root | Saved plan | Actions |
| --- | --- | --- |
| Model | `infra/azure/model/rag-review.tfplan` | 6 creates, 0 changes, 0 destroys |
| Search | `infra/azure/search/rag-review.tfplan` | 3 creates, 0 changes, 0 destroys |

Apply model first, then Search. Model creates the resource group, USD 5 monthly
budget with notifications, keyless OpenAI account, two GlobalStandard deployments
and developer inference role. Search creates a Free service in that group and
the developer's two service-scoped ingestion roles. Neither plan deploys the app,
publishes an image, uploads the corpus or invokes inference. The app plan follows
successful staging publication/evaluation because it needs an actual receipt,
index and calibrated cutoff. No placeholder production index or receipt is used.

Live read-only checks succeeded:

- Azure CLI selected account is enabled; Microsoft.Search is Registered.
- No Search services exist in the selected subscription.
- East US 2 lists text-embedding-3-small version 1 and gpt-5-mini version
  2025-08-07 with GlobalStandard support.
- GlobalStandard quota for each selected model reports zero used and 1,000 units
  available. Proposed capacities are 1 for embeddings and 10 for chat.
- Saved Search plan uses `free`, `eastus2` and local authentication disabled.
- Both providers have automatic registration disabled.

Listing a model and available quota does not guarantee successful provisioning.
Free Search capacity is only established by actual creation. Stop on failure;
no automatic paid-tier, region or authentication fallback is authorized.

## Costs and subsequent inference approval

Search Free has no service capacity charge. OpenAI deployments here use
GlobalStandard token billing rather than provisioned throughput. Resource creation
performs no embeddings or chat calls. The USD 5 budget sends notifications and is
not a spending cap. Container hosting and transfer are outside these first two
plans and require a later app/cost review.

The Microsoft Retail Prices API was queried on November 18, 2026 for USD,
East US 2, Foundry Models. Its matching global text-embedding-3-small meter is
USD 0.00002 per 1,000 tokens (USD 0.02 per million), effective June 1, 2024.
The public response is saved at `backend/artifacts/rag-price-review.json`.
The ingestion code's maximum 100 batches of 16,000 tokens bounds ingestion input
to 1.6 million tokens, or USD 0.032 at that retail rate, before taxes or transfer.
Actual accepted corpus token count will be recorded before ingestion.

The returned GPT-5 mini meters were Priority Processing, not the selected standard
SKU. They are not substituted as a standard quote. Microsoft's August 2025
announcement lists global standard USD 0.25 input / USD 2 output per million,
but that is historical evidence, not a newly verified quote. The current pricing
page could not be retrieved. Confirm the selected standard rate before approving
chat evaluation. Corpus ingestion, curated-only calibration (20 cases), full
acceptance (50 cases), repeated tuning and hosted-app costs remain separate.

Next approval is limited to applying the two saved infrastructure plans. Keep
inference and publication explicit. Refresh/review plans if Azure state or inputs
change before application. Preserve state, and tear down app before Search before
model/group when the experiment ends.

Sources:

- [Microsoft Retail Prices API](https://prices.azure.com/api/retail/prices)
- [Search Free limits](https://learn.microsoft.com/en-us/azure/search/search-limits-quotas-capacity)
- [Microsoft's historical GPT-5 pricing announcement](https://devblogs.microsoft.com/foundry/whats-new-in-azure-ai-foundry-august-2025/)

## Applied result — November 18, 2026

The owner approved moving forward with the two reviewed infrastructure plans.
Model apply succeeded: 6 added, 0 changed, 0 destroyed. The resource group,
USD 5 budget notifications, keyless OpenAI account, pinned chat and embedding
GlobalStandard deployments, and developer role now exist. State is retained.
No inference was invoked.

Search creation in East US 2 failed with HTTP 400,
`InsufficientResourcesAvailable`: Azure reported insufficient regional resources
for new services. No Search service or ingestion roles were created according
to Terraform state. No paid tier or authentication fallback was attempted.

A separate Central US Free alternative is prepared as
`infra/azure/search/rag-centralus.tfplan`, retaining the same existing resource
group, API-key restriction and scoped ingestion roles. Applying it requires an
explicit region choice. The model account stays in East US 2; document requests
would cross regions, so transfer/latency assumptions must be included in later
app/inference acceptance. Free availability in Central US is not established
by planning. No Container App deployment, GHCR publication, corpus upload or
inference has occurred in this phase. Live acceptance task 6.4 stays open.

## Central US result — November 18, 2026

The owner explicitly approved Central US. Applying the saved alternative succeeded:
3 added, 0 changed, 0 destroyed. Search Free is running with provisioning state
Succeeded and API-key authentication disabled. Both developer ingestion roles
were created. Private Search inputs retain `centralus` to prevent an unintended
region change on subsequent plans. The model resources remain in East US 2.
No Container App, image publication, document upload or inference occurred.
The live service returns the display name “Central US”; verification normalizes
it to the ARM location `centralus`. State is retained for both roots.

A live read-only Search index listing using explicit developer Azure CLI Entra
credentials also succeeded and returned zero indexes. This confirms developer
data-plane access on the Free service; it does not establish the future app
identity's Reader access, which remains a separate live acceptance check.

## Corpus ingestion and first retrieval measurement — November 18, 2026

Following owner approval to continue, the 15 approved snapshots were embedded as
167 chunks. Exact input usage was 35,950 embedding tokens in 11 batches. At the
verified USD 0.02/million retail rate, this estimates USD 0.000719 for ingestion
(excluding taxes/transfer; not an invoice). The initial embedding deployment
reported 1,000 tokens/minute and one request per ten seconds, insufficient for
the prepared batches. A reviewed model-only Terraform plan updated its
GlobalStandard capacity from 1 to 50 (50,000 tokens/minute), with no new resources
or change to model, version or token billing. Private plan inputs retain 50.

The inactive owned Search generation contains 167 chunks plus one manifest
sentinel. Schema, count, manifest fingerprints, query-visible chunk IDs and a
stored-vector self-match were verified live. The self-match returned score 1.0.
Search reported zero storage bytes at the first statistics lookup, which may lag
index publication; this is not accepted as a final physical-capacity measurement.
The staging receipt and vector cache are ignored private artifacts, not an active
app receipt. The provisional 0.7 cutoff has not been calibrated or approved.

Publication initially stopped after upload because the pinned Search SDK returns
`get_index_statistics` as a dictionary, while the implementation expected object
attributes. The shared check and regression fixtures were corrected; all 416
backend tests pass with 100% statements/branches. Existing uploaded vectors were
verified read-only, with no repeated corpus embedding or automatic retry. The
container must be rebuilt/reviewed with this fix before eventual publication.

A separate curated-only retrieval measurement embedded 20 questions (285 tokens)
and queried vector-only exhaustive Search with top four and the lowest permitted
score cutoff to inspect ranking. Strict supporting-passage recall was 17/20.
Failures were `curated-04`, `curated-05` and `curated-10`; their frozen expected
passages were absent from the top four. Some returned passages contain related or
equivalent facts, but frozen expectations were not weakened after observing the
results. Minimum supporting score among the 17 successes was 0.61472404; this is
not an accepted cutoff. Lowering a threshold cannot recover absent top-four hits.

Combined measured embedding input is 36,235 tokens (estimated USD 0.0007247 at
the dated retail rate). No chat calls, held-out cases, negative answer evaluation,
app activation or GHCR publication occurred. The required 100% curated retrieval
gate is not met; task 6.4 remains open. Retain the failed measurement and frozen
questions. Improve/review retrieval before rerunning acceptance; do not tune on
the held-out set or claim live semantic acceptance from the stored-vector probe.

## Retrieval refinement — November 18, 2026

The owner approved heading-only exclusion and smaller-passage testing. Retained
chunk format 2 removes four heading-only entries and keeps the original
2,000-character cap, 200-character overlap, raw passage embedding inputs and
vector-only top-four Search. The 1,000-character candidate scored 18/20 but
introduced a new miss; the 700-character candidate scored 17/20. Continuation
context experiments scored 17/20 with document/section metadata and 18/20 with
section-only metadata, also introducing new misses. These variants were not
adopted. No test expectations were relaxed.

A second inactive Search generation was published with 163 passages plus its
format-2 manifest. Exact unchanged passage text reused original model-compatible
vectors; publication and live query verification needed no additional inference.
Live curated recall@4 at the lowest diagnostic cutoff is 18/20, up from 17/20,
with no newly failing cases. `curated-04` and `curated-05` remain failures. The
cutoff is still uncalibrated; this does not meet the 20/20 acceptance gate.
Both owned indexes are retained. A third generation must not be created until
an explicitly approved owned-generation retirement frees the two-generation slot.

Receipts/sentinels now use format 2 and runtime/packaging reject format 1. The
corpus fingerprint still identifies the same approved source snapshots; chunk
format identifies the representation separately. Original sampling uses the
format-1 chunker solely for provenance, so cases.json remains unchanged (SHA-256
`59e5b4eb45060df36d69a6d3393a4c9e47b5a584457c6f88c67de2cb926e8763`).
All 50 expected passage quotations still validate against current chunks.
No held-out questions, negative answer evaluations or chat calls were run.
All 418 backend tests pass with 100% statement/branch coverage. Live acceptance
stays open, with no app activation or image publication.

## Hybrid third-slot result

The owner approved temporarily retaining all three Free indexes. The original
167-passage index and 163-passage vector baseline are intact. The new inactive
format-3 hybrid index has 163 passages plus its manifest. No index was deleted.
Publication explicitly used --allow-third-generation; the default remains two
owned generations and the hard three-index/service storage limits still apply.

All-field hybrid retrieval and four vector-weight variants remained at 18/20.
Content-only keyword ranking with default vector weight 1 reached 20/20. The
actual retrieval implementation verified 20/20 after filtering at RRF cutoff
0.031513, now frozen against the current query profile and unchanged case SHA.
Maximum evidence was 5,233 characters across at most four passages. No new
embedding calls, chat calls or held-out queries occurred in this phase. The
curated gate is met; full live acceptance task 6.4 is still open. No public
receipt, image publication or application activation has occurred.

## Held-out and answer assessment result

After the owner approved proceeding, the first held-out retrieval run scored
10/20 at the unchanged frozen cutoff, failing the 18/20 target. Full frozen-corpus
answer assessment passed all ten negative abstentions. Codex source-support review
found 32 of 36 substantive answers fully supported; four fail. Four held-out
positive questions abstained. This is failed acceptance, not deployment approval.
The exact standard GPT-5 mini rates were finally verified via a broader retail
API query that includes capitalized `GPT 5 Mini` meters: USD 0.25/M input,
0.025/M cached input, and 2/M output, East US 2 global, effective August 1, 2025.
Earlier narrow lowercase-mini filters had omitted these meters.

A model-only plan raised chat capacity 10 -> 100 quota units for the bounded run;
pinned model/version and GlobalStandard token billing are unchanged. No retry
policy was relaxed. An initial local paragraph-provenance bug was fixed and
regression-tested; only its failed-before-generation case was manually replayed,
with both assessment versions retained. See azure-rag-acceptance.md for details.
Updated application documentation candidates are prepared but not accepted or
uploaded; frozen snapshots and expected evidence remain unchanged. No app, image
publication or index deletion occurred. Task 6.4 remains open.
