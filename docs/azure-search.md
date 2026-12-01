# Azure AI Search deployment

This root is separate from `infra/azure/model` and `infra/azure/app`. It uses the
existing model resource group, covered by that group's budget, and never creates
or destroys the group. Keep Terraform state for all roots. Deployment remains
explicit: writing or testing this configuration does not create Azure resources.

## Planning evidence, November 17, 2026

The owner ran `az provider register --namespace Microsoft.Search --wait` and
reported no existing Free service in the subscription and no Search services in
East US 2. The provider lists East US 2. Confirm registration with
`az provider show --namespace Microsoft.Search --query registrationState -o tsv`
before applying. Resource-type region support and an unused Free entitlement do
not prove available Free SKU capacity. A successful creation is the availability
test. No Free service creation has been verified for this change.

Prefer `eastus2`. A different US region must be selected and reviewed explicitly;
never retry another region or paid SKU automatically. The SKU is fixed to `free`.
The observed Free limits were three indexes, 50 MB document storage and 25 MB
vector storage; validate actual index statistics and fit before publication.
Normally retain an active and one staging/rollback generation. An explicitly
approved temporary comparison may use the third Free slot with
--allow-third-generation, preserving both baselines. Never exceed three total
indexes or delete unrelated
indexes. Embeddings, generation, hosting and transfer are separate costs.

Free supports inbound Entra RBAC. The Free restriction on Search-managed identity
concerns outbound connections. This app creates vectors itself; Search does not
need an outbound identity, indexer, skillset or integrated vectorizer. API-key
authentication is disabled in Terraform. Assign the ingestion developer both
Search Service Contributor and Search Index Data Contributor at service scope.
The application root must assign its existing user-assigned identity only Search
Index Data Reader, also scoped to this service.

Validate access using a document query against a known test index after bounded
RBAC propagation checks. Listing index definitions is not a Reader-role test.
Also verify runtime index administration/upload is denied. The SDK token scope
is `https://search.azure.com/.default`; a direct Container Apps identity-endpoint
request instead uses `resource=https://search.azure.com` and selects the runtime
`client_id`. Do not print tokens or place them in URLs.

## Paid reference and budget

The owner's matching Azure Retail Prices API response gives **East US Basic Unit,
USD 0.101/search-unit/hour**, reviewed November 17, 2026, effective August 1, 2016.
One unit costs USD 2.424 for 24 hours, USD 72.72 for 720 hours and USD 73.73 for
730 hours. This is an East US reference, **not an East US 2 quote**. Search alone
reaches USD 5 in about 49.5 hours. Capacity charges include idle time and multiply
by replicas and partitions. No previous below-USD-5 acceptance covers this RAG
architecture. Budget alerts do not stop charges. Obtain a fresh region/currency
quote and explicit budget decision before introducing any paid tier.

## Review and teardown

Copy the synthetic `.tfvars.example` into an ignored private input file. Supply
the model root's group and the selected tenant/subscription; retain these privately.
Review `terraform plan` before applying. This root has no API-key outputs.
Teardown order is app/runtime Search role, Search/indexes/ingestion roles, then
model/budget/group. Keep state and rollback receipts. Public GHCR image deletion
is separate. Never delete the shared group as an implicit Search cleanup.

Sources:

- [Enable roles, including Free](https://learn.microsoft.com/en-us/azure/search/search-security-enable-roles)
- [Search RBAC](https://learn.microsoft.com/en-us/azure/search/search-security-rbac)
- [Limits](https://learn.microsoft.com/en-us/azure/search/search-limits-quotas-capacity)
- [Regional capacity](https://learn.microsoft.com/en-us/azure/search/search-region-capacity)
- [Retail Prices API](https://prices.azure.com/api/retail/prices)

## Separately authorized live acceptance

No steps below have been run for RAG. Review resource and inference costs first.

1. Apply the reviewed model/Search plans, using Free only. Stop on capacity or
   quota errors; retain state and record the actual selected region and SKU.
2. Ingest the approved corpus into an inactive owned generation with the explicit
   command in `azure-rag.md`. Publication checks service-wide storage across all
   indexes, schema, per-item results and bounded query visibility. Inspect actual
   Free limits and statistics; never remove unrelated indexes to fit.
3. Verify the app's user-assigned identity against that known inactive index.
   `backend/scripts/check-search-runtime.py --inactive-index <owned-generation>`
   requires managed-identity settings, queries the manifest and a document, and
   tests that upload is denied with HTTP 403. It retries only read authentication
   failures, at most five attempts with 15-second spacing. Run the reviewed script
   in the Container App's authenticated shell (temporary `/tmp` is writable),
   with `PYTHONPATH=/app`; it is intentionally excluded from production packaging.
   It makes no embedding/chat calls and never lists index definitions. It refuses
   the configured active index. If roles are incorrectly permissive, it can leave
   a labeled synthetic permission-probe document in the inactive index: stop
   activation, correct the role and review/rebuild that staging generation.
4. Use curated-only evaluation to assess evidence sufficiency and retrieval quality.
   Freeze the evaluation configuration in the reviewed receipt, then run the
   separate full acceptance and manual claim-support review described in
   `documents/evaluation/README.md`. Record actual counts, latency and usage;
   mocked results never count as semantic acceptance.
5. Only after acceptance, bundle the matching receipt and select the same index,
   corpus/model hashes in the app root. Check readiness and a known
   owner query. Rehearse rollback by selecting the retained prior image/receipt
   and matching configuration; verify its manifest and known query before
   discarding the unsuccessful generation. No automatic activation or deletion
   occurs. Initial deployment has no prior RAG generation to roll back to; keep
   the service unavailable if initial acceptance fails.
