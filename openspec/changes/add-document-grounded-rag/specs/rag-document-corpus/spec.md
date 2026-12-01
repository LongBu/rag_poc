# Spec Delta

## Purpose

Provide a small, reproducible corpus of public application documentation and Microsoft Learn articles for inspectable document-grounded chat.

## ADDED Requirements

### Requirement: Curated sources and provenance
The corpus SHALL include nine explicitly selected application sources, including cost documentation, a dedicated implementation-accurate RAG document and two Terraform exports and six Microsoft Learn articles with stable document IDs, titles, original URLs or repository paths, snapshot dates, checksums and attribution. Initial indexing SHALL include all nine application sources and all six Learn articles: RAG, vector, hybrid, embeddings, managed identity and search-index creation. Cost evidence SHALL preserve its pricing date, region, currency and assumptions and SHALL NOT be represented as live pricing or actual account charges.

#### Scenario: Inspect the corpus
- **WHEN** the owner reviews the manifest
- **THEN** every snapshot has a traceable source and an explicit indexed or staged status

### Requirement: Explicit document preparation
Document downloads SHALL occur only through a separate owner-run preparation command using the reviewed source list. Reference articles SHALL be acquired from explicitly licensed public repository versions pinned to a Git revision, preserving source paths, canonical Learn links, source/retrieval dates, attribution and license notices. Current Learn HTML exports without verified source-specific redistribution terms SHALL NOT be used. Required includes SHALL be explicitly allowlisted and pinned to the same revision; license-notice integrity SHALL be verified before acquisition. Preparation SHALL reject failed downloads, empty content and unresolved documentation includes, preserve attribution, and emit local UTF-8 Markdown or text snapshots. Query handling and ordinary image builds SHALL NOT download articles.

#### Scenario: A source changes or fails
- **WHEN** a download fails validation or differs from the reviewed checksum
- **THEN** preparation reports the source and requires review before accepting the replacement, preserving previously usable snapshots

### Requirement: Safe bounded ingestion
Ingestion SHALL accept only manifest-selected Markdown/text inputs, at most 20 documents and 10 MiB total input, with each input at most 1 MiB. It SHALL reject duplicate IDs, unsupported formats, escaping paths/symlinks, private configuration/state/log files and invalid UTF-8. Only public-safe content approved for inclusion in public application images SHALL be indexed. Automated secret checks and manual review SHALL cover every snapshot body and source/manifest metadata before embedding, upload or packaging. Azure/GitHub and other credentials, passwords, keys, tokens, secret-bearing connection strings, private configuration and real account-linked identifiers SHALL be excluded or replaced with labeled synthetic examples. Approval SHALL bind to the exact content hash; modified/unreviewed content and unresolved findings SHALL block ingestion and packaging. Finding reports SHALL NOT disclose secret values.

#### Scenario: Private or unsupported input
- **WHEN** a manifest references private Terraform inputs, a credential file, an external symlink or a PDF
- **THEN** ingestion fails before replacing the usable index

#### Scenario: Sensitive content in an allowed source
- **WHEN** a selected document, Terraform export or metadata contains a credential or real account-linked identifier
- **THEN** it is withheld from embedding, indexing and public packaging until sanitized and reviewed, without printing the sensitive value in findings

#### Scenario: Approved snapshot changes
- **WHEN** a snapshot differs from its approved content hash
- **THEN** prior approval is invalid and the changed content requires automated checks and manual review before ingestion or packaging

### Requirement: Reproducible Search index publication
Ingestion SHALL generate deterministic bounded chunks with source IDs and locations, record the corpus fingerprint, index format version and embedding model/version/dimensions, and publish a new inactive Azure AI Search index. Activation SHALL occur only after per-document upload success, schema/count checks and query visibility verification. A failed rebuild SHALL preserve the active generation. Rebuilding identical inputs SHALL produce identical chunk content and IDs. Deleted or staged documents SHALL not remain queryable by the application after a new generation is activated.

Attribution and provenance SHALL remain in the reviewed snapshots and license notices, but chunks containing only attribution, provenance metadata or license text SHALL NOT be eligible as answer evidence.

#### Scenario: Partial rebuild failure
- **WHEN** parsing or indexing fails
- **THEN** the previously active Search index remains selected and usable and ingestion exits unsuccessfully

#### Scenario: Remove a document
- **WHEN** a document is removed from the indexed manifest and a new generation is successfully activated
- **THEN** retrieval returns none of its passages

### Requirement: Explicit bounded embedding ingestion
Ingestion SHALL embed reviewed chunks only through an explicit bounded command using keyless developer authentication. It SHALL validate all inputs before billable calls, reuse compatible vectors in a local ingestion artifact for unchanged chunks, record embedding usage and validate vector shape/association before upload and activation. Ordinary image builds and offline CI SHALL not call embedding services.

#### Scenario: Failed embedding batch
- **WHEN** a provider batch fails or returns missing, malformed or misassociated vectors
- **THEN** ingestion exits unsuccessfully without activating the incomplete Search index

#### Scenario: Unchanged corpus rebuild
- **WHEN** reviewed chunks and embedding configuration match a valid local ingestion artifact
- **THEN** ingestion reuses the compatible vectors without new embedding calls

### Requirement: Search index generation isolation
Ingestion SHALL use at most an active and one staging/rollback index within verified service quotas. Every generation SHALL carry a corpus/model manifest accessible to the read-only runtime. Queries SHALL target only the explicitly activated generation and matching fingerprints. Index cleanup SHALL affect only owned generations and never delete an unrelated index to obtain capacity.

#### Scenario: Upload partially succeeds
- **WHEN** a batch returns success at the transport level but one document fails
- **THEN** ingestion reports failure and does not activate that generation

#### Scenario: Insufficient index slots or storage
- **WHEN** a new generation cannot fit within the selected Search service limits
- **THEN** ingestion stops before activation and requests explicit owned-generation cleanup or a reviewed capacity decision
