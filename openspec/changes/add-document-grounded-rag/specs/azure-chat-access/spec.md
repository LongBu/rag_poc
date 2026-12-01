# Spec Delta

## MODIFIED Requirements

### Requirement: Model-only answers
The application SHALL use the selected Azure model and only the current question with bounded Azure AI Search vector retrieval from the curated corpus, without request-time browsing, external tools or model fallback. The UI SHALL explain that sources are document snapshots, not live verification, and show validated citations alongside answers. Citations SHALL be collapsed by default and expand accessibly to display a short supporting excerpt, source title and safe source link as plain text; no separate retrieved-passage viewer is required.

#### Scenario: Expand a citation
- **WHEN** the owner activates a collapsed citation using a pointer or keyboard
- **THEN** it reveals the cited supporting excerpt, title and source link without rendering source HTML or fetching a new model answer

#### Scenario: Time-sensitive question
- **WHEN** a user requests current information
- **THEN** the application searches only its indexed document snapshots, displays available source dates and makes no live-source verification claim

### Requirement: Bounded conversational API
POST `/query` SHALL process independent questions with the existing 4,000-code-point prompt limit and 256 KiB request limit. Browser and normal CLI clients SHALL omit history. The server SHALL accept optional legacy history under the existing shape, ten-pair and 32,000-combined-code-point validation limits, then discard it before embedding, retrieval or generation. The server SHALL enforce a maximum 512 completion tokens, including provider reasoning where applicable. It SHALL return complete non-streamed text and normalized chat input/output usage, separate query embedding usage and a validated sources array. Retrieved passages SHALL be added by the server within the separate documented message budget; clients SHALL NOT supply sources or retrieval settings.

#### Scenario: Valid follow-up
- **WHEN** the owner submits another valid prompt, optionally with validated legacy conversation pairs
- **THEN** it is treated as an independent question: prior pairs are ignored, retrieval uses only that prompt and any generation receives only server instructions, the current prompt and retrieved evidence, returning text and nonnegative integer usage

#### Scenario: Malformed or excessive input
- **WHEN** input violates shape, role, Unicode, size, pair count, or client-controlled generation rules
- **THEN** the API rejects it before inference

#### Scenario: Reasoning exhausts the completion budget
- **WHEN** the provider returns no usable text within the configured cap
- **THEN** the application shows a safe failure without a fabricated answer, an automatic retry, or an automatic token-budget increase

### Requirement: Owner-isolated browser persistence
The frontend SHALL retain versioned local history keyed by Azure tenant and owner identity, bounded to the newest 100 completed exchanges and 1 MiB UTF-8 JSON. Restore SHALL occur only after owner authentication. Clear/logout and cross-tab invalidation SHALL prevent late responses from recreating erased history. Source citations SHALL persist with each exchange and restore as validated safe links with bounded supporting excerpts when present. Legacy source entries without excerpts SHALL remain readable without fabricated quotations. Existing saved exchanges without sources SHALL restore without fabricated citations. Storage failures SHALL be visible and allow in-memory use. Retained exchanges SHALL be display-only and SHALL NOT be sent as query context. The UI SHALL explain that each question is independent.

#### Scenario: Refresh and reopen
- **WHEN** the same Azure owner signs in after refresh or reopening
- **THEN** valid retained messages restore in order with retention and independent-question notices

#### Scenario: Clear during inference
- **WHEN** the owner clears or logs out while a request or another tab is active
- **THEN** saved messages are removed and stale responses/tabs cannot recreate them

#### Scenario: AWS-origin history
- **WHEN** the Azure site first loads after migration
- **THEN** AWS-origin localStorage is not imported or assigned to an Azure owner, and documentation explains the origin boundary and manual clearing

### Requirement: Public application image distribution
The release workflow SHALL publish application images to public GitHub Container Registry and verify anonymous pulling of the deployment digest. Images SHALL exclude credentials, Terraform state/plans, private configuration, logs, and conversation data from all layers. Only reviewed public-safe corpus snapshots and non-secret deployment receipts SHALL be bundled; Search vectors and ingestion caches SHALL remain outside images. Documentation SHALL explain that image contents, including approved document snapshots, are publicly inspectable independently of repository visibility.

#### Scenario: Image publication
- **WHEN** a tested image is released
- **THEN** its exact digest is anonymously pullable and image-layer checks confirm that only intended application artifacts and dependencies are included

#### Scenario: Private source repository
- **WHEN** an image is published from a private repository
- **THEN** the release documentation identifies the image as public and runtime owner authentication still protects model queries

#### Scenario: Azure teardown
- **WHEN** Terraform-managed Azure resources are destroyed
- **THEN** published GHCR versions remain available until separately requested package cleanup and the documented rollback digest is identified

### Requirement: Reproducible Azure provisioning
Terraform SHALL provision reviewable Azure chat/embedding model, Search and application resources with separate state and keyless runtime inference. Runtime inference permissions SHALL be scoped to the project's model account. Container images SHALL use anonymous public GHCR pulls pinned by digest. Outputs SHALL identify chat and embedding deployments, embedding model/version/dimensions, Search endpoint/index configuration, tenant, client identifiers and application URL without credentials.

#### Scenario: Runtime identity
- **WHEN** the application invokes the model
- **THEN** its managed identity has inference access at the dedicated model-account scope without subscription-management permissions or model API keys

#### Scenario: Reviewable stages
- **WHEN** a user reviews model bootstrap, application bootstrap, or application activation plans
- **THEN** each plan identifies only that stage's intended resources and preserves previously managed state
