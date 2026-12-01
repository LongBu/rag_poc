# Proposal

## Why

The Azure chat answers from model knowledge alone. A small, inspectable collection of application documentation and Microsoft Learn articles will let the owner test retrieval, source citations and honest handling of unsupported questions while learning embedding-based semantic retrieval using Azure AI Search for Azure-focused engineering experience.

## What Changes

- Curate nine public-safe application sources, including cost documentation, a dedicated RAG document and the two selected Terraform exports, plus explicitly licensed public repository versions of six Microsoft Learn articles, pinned to a recorded revision with license notices and canonical Learn citation links. Record original URLs, download locations, snapshot dates, checksums and attribution; initially index all fifteen reviewed sources. Require automated secret checks and manual review of snapshot bodies and metadata for credentials, passwords, tokens and account-linked identifiers before indexing or public packaging.
- Add an explicit local ingestion command for allowlisted Markdown/text snapshots, deterministic chunking and a reproducible, versioned Azure AI Search vector index. Article downloading is a separate preparation step, never request-time browsing.
- Make each request independent: embed only its current question and generate only from that question and retrieved evidence. Retain browser transcripts for display, never as model context.
- Retrieve bounded passages before generating answers, return validated source references, show expandable citations with short supporting excerpts, titles and source links, and retain them through browser refresh/clear/logout behavior.
- Treat questions about this application and documented general Azure concepts as equal goals. Distinguish implemented application behavior from general Azure capabilities, with evidence for each claim.
- Replace the model-only contract with document-grounded answers and a clear insufficient-evidence response with a brief documented-coverage reminder and no model-knowledge fallback. Preserve authentication, request limits, completion caps and single-process admission.
- Use Azure OpenAI embeddings and Azure AI Search hybrid queries with keyless ingestion/query access, versioned index activation, model/dimension compatibility checks and measured retrieval evaluation. Use RRF for candidate ranking, not as an absolute answerability cutoff; assess evidence sufficiency and grounding separately. Exclude attribution-only passages from answer evidence while preserving notices. Preserve failed evaluation results and require a fresh versioned held-out set after retrieval, corpus or grounding changes. Prefer a verified eligible Free-tier service for the small corpus; paid tiers require a fresh quote and explicit budget decision. Semantic ranker, agentic retrieval, integrated vectorization, PDFs, uploads, crawling, MCP and automatic refresh are out of scope.

## Capabilities

### New Capabilities

- `rag-document-corpus`: Curated repository/Microsoft Learn snapshots, provenance, safe ingestion, embedding generation and reproducible indexing.
- `grounded-chat`: Bounded semantic retrieval, document-grounded answers, validated citations, abstention and evaluation cases.

### Modified Capabilities

- `azure-chat-access`: Replace model-only answers, extend responses/history with sources, and disclose the public corpus in image releases while preserving existing identity/privacy contracts.

## Impact

Backend query orchestration/model messages and direct CLI behavior; frontend response validation, transcript and persisted history; a documents manifest and ingestion command; Docker context/image allowlists; tests, CI and operating/cost documentation. Add the embedding deployment to the existing Azure model root and embedding configuration to the app root, retaining account-scoped managed identity access. Add a separate infra/azure/search Terraform root and a pinned Azure Search SDK dependency. Store vectors and searchable chunks in Azure AI Search; the application generates embeddings explicitly and submits hybrid BM25/embedding queries with final top-four results and recalibrated RRF-score filtering. Give the runtime read-only Search access and separate ingestion administration rights. Plans must account for Search tier/idle/storage costs, ingestion/query embedding costs and extra retrieved input tokens and the fact that bundled source snapshots are publicly downloadable in GHCR images. Search vectors are not bundled in the image.
