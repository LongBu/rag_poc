# Reviewed document corpus

The manifest approves nine application snapshots and six historical public Azure
articles. Approval binds each body's SHA-256 and its metadata hash. All fifteen
are initially indexed. Application exports describe the reviewed working tree;
they are snapshots, not a claim that cloud deployment has occurred.

The six reference articles come from MicrosoftDocs/azure-docs revision
`d3f6cad1dc6eb96ad90d7b407b9147605435952c` (August 2024). They may be older than
current Azure behavior. Citation titles and snapshot headers disclose that age;
canonical Learn links can show newer content. The manifest records the exact
immutable `download_url`, source date, source revision, attribution and changes.
The corresponding CC BY 4.0 documentation license, MIT code license and third
party notices are bundled unchanged in `licenses/`. This resolves the earlier
redistribution blocker for these public revisions only.

From the repository root, prepare any manifest ID explicitly:

```sh
PYTHONPATH=backend/src backend/.venv/bin/python -m bedrock_chat.corpus app-readme
PYTHONPATH=backend/src backend/.venv/bin/python -m bedrock_chat.corpus rag-overview
```

The same command accepts `vector-search`, `hybrid-search`, `embeddings`,
`managed-identity`, `search-index`, and each application ID in the manifest.
Reference acquisition permits only the six pinned article URLs, two pinned
license notices, and the single pinned embeddings deprecation include. It
verifies license hashes, limits each response to 2 MiB with a 30-second socket
timeout, rejects unapproved redirects, invalid UTF-8 and unresolved includes,
and limits prepared snapshots to 1 MiB. No current Learn HTML is scraped.

Candidates and provenance sidecars go to ignored
`backend/artifacts/corpus-candidates/`. Preparation never overwrites accepted
snapshots, approves content, embeds text or uploads an index. To accept changes,
review the entire body and metadata, verify source/title/licensing and run
`secret_findings` from `bedrock_chat.corpus`. Remove credentials, passwords,
tokens, secret connections and real account-linked identifiers; use labeled
synthetic examples. Automated checks supplement manual review. Record both
content and metadata approval hashes; any change invalidates approval.

The current reference modifications remove front matter and HTML comments,
inline the allowlisted deprecation include, replace illustrative account UUIDs
with labeled synthetic values, and add attribution/age notices. Review metadata
records these changes. Approved snapshots are intended public image contents.
Vectors, private configuration, candidate exports and evaluation results are not.

The original chunk format produced 167 chunks, with 139 substantive passages
eligible for the frozen random evaluation sample. Chunk format 2 omits four
heading-only entries, producing 163 passages. Sampling provenance remains tied
to format 1; the frozen questions and expected evidence do not change. See [evaluation/README.md](evaluation/README.md)
and [the RAG operating guide](../docs/azure-rag.md). The corpus was ingested into
the Central US Free Search service during the November 2026 deployment. That
service and its activation receipt were removed during the December 1 teardown;
there is no active Search service or receipt in this checkout. The historical
deployment's evaluation results and final acceptance status are recorded in
[`docs/azure-rag-resume.md`](../docs/azure-rag-resume.md). A future deployment
must create a new Search index and generate a matching receipt; the old receipt
must not be reused.
