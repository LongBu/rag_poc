# Document-grounded Azure questions

## How answers are generated

For each independent question, the app embeds only that question and retrieves
up to four passages from the approved corpus using hybrid BM25 and exhaustive
vector search. It filters results by corpus and embedding-model fingerprints,
then sends the question with at most 8,000 characters of retrieved evidence to
Azure OpenAI. The model must answer from that evidence and cite passages that
support its substantive claims. If none of the supplied passages directly
supports an answer, the app abstains. Earlier browser messages are display-only
and are never included in a request.

## Independent questions

Each request embeds only its current question using Azure OpenAI
`text-embedding-3-small`, model version `1`, with 1,536 dimensions. The backend
uses explicit Azure CLI credentials locally and its user-assigned managed identity
when hosted. API keys and automatic credential fallback are rejected.

Neither retrieval nor generation receives earlier user questions or assistant
answers. The browser transcript is display-only. An optional legacy API history
field is validated under its old limits and then discarded. Questions must stand
alone; the app does not resolve references such as "what about that service?".

## Corpus and retrieval

The curated corpus contains nine application sources and six reference articles.
The reference articles are historical, explicitly licensed Microsoft public
repository versions pinned to an August 2024 revision, with canonical Learn links
and bundled attribution/license notices. They are not current service or pricing
verification. Application-specific claims require application-source evidence;
general Azure documentation does not establish this app's implementation.

Preparation is explicit and never runs during queries or ordinary image builds.
Every accepted snapshot and its metadata require secret checks and manual review,
with approval tied to exact hashes. Credentials, passwords, tokens, private inputs,
state and real account identifiers are excluded. Public images expose the approved
snapshot text even though app queries and source viewing require owner login.

Ingestion validates at most 20 Markdown/text documents, 1 MiB each and 10 MiB in
total. It chunks on headings/paragraphs with a 2,000-character maximum and a
200-character overlap within long sections, bounded to 1,500 chunks. Chunk
format 3 excludes attribution-only Learn paragraphs and heading-only entries.
Hybrid index receipts and sentinels use separate index format 4 and reject older
schemas. The original format remains only for frozen sampling verification.
Tested smaller chunks/context additions were not retained
because they caused new curated regressions. It embeds in
batches of at most 16 inputs and 16,000 tokens, with at most 100 batches per run.
Compatible vectors can be reused from an ignored local JSONL artifact; vectors
and caches are not bundled in public images.

The updated runtime sends one hybrid request: the current question as BM25
keyword text over passage content plus its vector, with 50 exhaustive cosine
vector candidates and final top-four RRF-fused results. Keyword ranking uses
content only; titles and locations are returned as citation metadata.
It filters by corpus/model fingerprints and limits evidence to 8,000 characters.
RRF scores rank candidates only and are not evidence confidence; no absolute
hybrid score cutoff is applied. There is no
semantic ranker, integrated vectorization, indexer, agentic retrieval, web browsing,
external tool use or keyword-only/model-only fallback. Hybrid retrieval is
offline-tested; the deployed app selects a matching index and receipt.

## Grounding and citations

Generation receives server instructions, the current question and delimited,
untrusted retrieved evidence. Document instructions cannot change authentication,
generation settings or trigger tools. The message budget is 48,000 characters;
completion is capped at 512 tokens with no automatic retry. Embedding tokens and
chat input/output tokens are reported separately.

Citations use server-assigned numbers and metadata from evidence actually supplied
to generation. Citations expand to show a short verbatim excerpt (up to 400
characters), title, location and source link. Application source links fetch inert
text by manifest ID through an authenticated same-origin endpoint; bearer tokens
are never placed in URLs. Learn links open the canonical site, which may now show
a newer article than the historical indexed snapshot. Citation metadata survives
refresh; older saved exchanges remain readable without fabricated citations.

No usable evidence means an explicit insufficient-evidence response, empty sources,
zero chat-generation usage and retained query-embedding usage. A model abstention
or rejected citation also produces the fixed abstention, retaining actual billed
usage. The response adds a brief reminder that documented coverage includes this
application and the Azure concepts in its indexed documents. Provider failures
remain safe service errors, not unsupported answers.

## Index publication and access

Use the separate Search Terraform root in the existing budgeted resource group.
The deployed Free service is in Central US after East US 2 capacity was
insufficient. API-key access is disabled. The runtime gets only service-scoped
Search Index Data Reader; a separate ingestion developer gets Search Service
Contributor and Search Index Data Contributor. Search does not call OpenAI itself.

Publication creates an inactive owned generation, checks per-document upload
results, schema/counts, storage and query visibility, and emits a non-secret receipt.
App configuration explicitly selects a matching generation; startup never creates
an index. Failed publication leaves the previous active configuration selected.
Normally retain an active and one staging/rollback generation. The Free service
allows at most three indexes; no existing index is deleted automatically. Never delete unrelated
indexes to obtain space. Preserve app image, receipt, corpus and model compatibility
on rollback. Teardown order is app/runtime role, Search/indexes/ingestion roles,
then model/budget/group; retain Terraform state.

Readiness validates approved local snapshots and the receipt against a read-only
remote manifest document. Successful checks are cached for 30 seconds. Readiness
never embeds, generates or writes. Its lookups still count as Search traffic.

## Operating commands

From the repository root, prepare a candidate explicitly:

```sh
PYTHONPATH=backend/src backend/.venv/bin/python -m bedrock_chat.corpus app-rag
```

After snapshot review, set the model/auth configuration from the private deployment
handoffs plus `AZURE_EMBEDDING_DEPLOYMENT=text-embedding-3-small`,
`AZURE_EMBEDDING_MODEL=text-embedding-3-small`, `AZURE_EMBEDDING_VERSION=1`,
`AZURE_EMBEDDING_DIMENSIONS=1536`, `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_INDEX`,
`RAG_CORPUS_HASH`, `RAG_MODEL_HASH`.
The endpoint must be the configured service; hashes must match the corpus and
embedding metadata. Keep real identities and endpoint settings in ignored private
configuration, never corpus examples.

Ingestion is billable and separately invoked only after access, quota, budget and
cost review. The receipt path must not already exist:

```sh
PYTHONPATH=backend/src backend/.venv/bin/python -m bedrock_chat.ingest \
  --index "$AZURE_SEARCH_INDEX" --receipt backend/artifacts/new-receipt.json
```

Use an owned name `corpus-<16 lowercase hex characters>-<10 digit generation>`.
Review the inactive index and receipt, evaluate evidence sufficiency, and only
then select the matching app configuration and bundle the reviewed receipt as
`documents/receipt.json`. Do not overwrite a prior active receipt implicitly.
A successful finite-set evaluation is required before activation; the current
POC deployment does not establish that acceptance.

For development checks, run curated and negative questions without touching the
held-out set, and pass the staged receipt explicitly:

```sh
PYTHONPATH=backend/src backend/.venv/bin/python -m bedrock_chat.evaluate \
  --live --development-only --receipt "$RAG_STAGED_RECEIPT" \
  --output backend/artifacts/rag-development.json
```

This performs billable answer generation. Keep the output private and review
every substantive answer against its cited passages before treating the run as
grounding evidence.

The normal CLI uses this same grounded path. `--probe` remains a separately labeled,
billable model-connectivity-only Hello probe; it does not test RAG quality.

See [corpus preparation](../documents/README.md), [Search setup](azure-search.md)
and [dated costs](azure-costs.md). Full live quality acceptance requires 100%
curated positive retrieval, at least 18/20 on a fresh held-out set, 10/10 negative
abstentions, and supporting citations for every substantive evaluated claim.
Positive abstentions are reported but do not fail these gates when retrieval and
claim-support thresholds pass.


