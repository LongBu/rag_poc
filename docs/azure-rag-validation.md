# Local RAG verification — November 17, 2026

Verified locally on branch `azure_with_rag`; these results do not establish live
Azure access, availability, cost or semantic answer quality.

| Check | Result |
| --- | --- |
| Backend Python 3.14.8 | 416 tests passed; 100% statements and branches, zero missing counters |
| Frontend | 202 tests passed; 100% statements, branches, functions and lines |
| Frontend production build | TypeScript and Vite passed |
| Model Terraform root | Format/validate passed; 19 mocked tests |
| Search Terraform root | Format/validate passed; 4 mocked tests |
| App Terraform root | Format/validate passed; 22 mocked tests |
| Python lock | Pipenv verify and hash-locked Linux dependency install passed |
| Frozen evaluation inspection | 50 cases validate against approved corpus; no quality claim |
| Linux/amd64 image | Build passed with approved-corpus packaging gate |
| Container HTTP smoke | Passed production unavailable-readiness and synthetic grounded paths; no network, non-root, read-only root filesystem |
| Image review | 13 layers, 13,668 files, configuration and history passed |
| OpenSpec | Strict change validation passed |
| Diff whitespace | Passed |

Reviewed local image manifest digest:
`sha256:07f5068ee2f4b0d7adda844eb1658327710e3d34c15a2eddbd6e4a57a3a5b1c1`.
No image was published. The image contains no fabricated deployment receipt:
production readiness returns 503 until a compatible real receipt and Search
manifest are available. Its tokenizer dependency is preloaded for offline use.

The corpus has 15 reviewed snapshots, 167 chunks and 139 eligible sampling
passages. Its fingerprint is
`988cb55651e6a6f560d3ec5964d0c9ca9c9ce02c978b34341ff33d2a49710eb0`.
Application snapshots remain frozen even if operating guides subsequently change;
refreshing a snapshot requires renewed approval and compatible evaluation cases.
The six public reference snapshots are from August 2024 and may be outdated.

Remaining acceptance task 6.4 is deliberately open. The explicit ingestion,
curated-only calibration, full evaluation, hash-bound manual claim review and
runtime Reader-role probe are implemented/documented and tested with synthetic
clients. Real Free provisioning/capacity, user-assigned identity query/write-denial,
staging publication/activation, cutoff calibration, recall, grounded answer claims
and rollback have not been verified. No RAG Azure resources were created, no
real documents uploaded, and no embedding or generation calls made. A real GitHub
Actions run is also unverified. Follow the separately authorized live runbook in
[azure-search.md](azure-search.md) and [evaluation](../documents/evaluation/README.md).

## Follow-up checks — November 18, 2026

Heading-only exclusion is implemented as chunk/index format 2 (163 passages).
Smaller-passage/context experiments were not adopted because they introduced
new curated misses. The retained candidate improved live curated recall@4 from
17/20 to 18/20 with frozen questions/evidence unchanged; acceptance still fails.
Both owned Search generations remain inactive. Held-out and chat evaluation
remain unperformed. Diagnostic embedding experiments in this implementation turn
used 111,648 tokens, approximately USD 0.002233 at the dated retail rate, excluding
taxes/transfer; this is not an invoice. Staging publication reused original
compatible vectors and made no inference calls.

The updated backend passes 418 tests with 100% statement/branch coverage.
The Linux/amd64 image rebuild, network-isolated read-only HTTP smoke, and
all-layer/config/history review passed (13 layers, 13,668 files). Latest reviewed
local image digest:
`sha256:51f1d717f07ab52af69ee8a7b52afb6070a737f7619b7effc351d260c93786c4`.
No image was published. Frontend/Terraform source did not change in this follow-up;
their earlier check results remain historical, not repeated runs. OpenSpec strict
validation passed and progress remains 23/24, with live acceptance task 6.4 open.

## Hybrid implementation checks — November 18, 2026

Hybrid BM25/vector request handling, searchable source fields, format-3 index
compatibility and RRF cutoff validation are implemented. Backend: 424 tests,
100% statements/branches. App Terraform: format/validate and 24 mock tests pass.
The local Linux/amd64 image builds; network-isolated read-only smoke and all-layer
review pass (13 layers, 13,668 files), digest
`sha256:18f57e96f6b75e0c1a6220d464e61ce860e7818385e4dcfbcf89a86cba2d2aa1`.
No frontend/model/Search Terraform source changed, so their older results are
historical, not rerun. No hybrid live recall or inference occurred. Explicit
retirement approval is pending for the oldest staging generation before the
hybrid comparison can occupy its slot. See [review](azure-rag-hybrid-review.md).

## Hybrid curated gate passed — November 18, 2026

The owner approved use of the third Free index slot instead of deleting either
baseline. All three indexes are present; no index was deleted. Provider-reported
aggregate storage is 10,722,332 bytes, below 50 MB; reported vector-index size is
zero for these exhaustive indexes. The publication guard defaults to two owned
generations and supports an explicit temporary third while enforcing the hard
three-index limit and aggregate storage checks.

Live all-field hybrid ranking initially remained at 18/20. Restricting BM25 to
passage content, retaining default vector weight 1 and 50 vector candidates,
reached 20/20. The actual retrieval function confirmed all 20 expected passages
within four usable results after filtering with frozen RRF cutoff 0.031513.
Maximum evidence was 5,233 characters. Comparison questions, expected quotes,
source snapshots and sampling provenance remain unchanged. Saved vectors were
reused: zero new embedding calls, zero chat calls, zero held-out queries.

Backend tests: 425 passed, exact 100% statement/branch coverage. The final local
Linux/amd64 image build, network-isolated read-only smoke and all-layer review
passed (13 layers, 13,668 files), digest
`sha256:beca8ff29695956380859252794c362a77e69fb270e95bc99927b4c60094a408`.
No image was published or app activated. Held-out recall, negative answer
abstention, semantic citation support, refreshed implementation snapshots and app
managed-identity access remain open; curated success is not full acceptance.

## Full frozen-corpus assessment failed — November 18, 2026

The first held-out run used the frozen 0.031513 cutoff and scored 10/20, below
18/20. The complete answer assessment passed 10/10 negative abstentions. Codex
semantic review found 32/36 substantive answers fully supported by their actual
cited passages; four failed. Four held-out positives abstained. No cutoff, query
profile, frozen questions or expected evidence changed after exposure. The
original held-out and initial answer artifacts remain preserved owner-only.

One local provenance check wrongly rejected a chunk whose paragraph whitespace
was normalized during chunking. Validation now applies the same normalization;
invented content still fails. Only that case was manually re-executed after the
fix, retaining the original failed record. Backend: 426 tests, exactly 100%
statements/branches. No other successful case was rerun to improve its score.

[The full assessment](azure-rag-acceptance.md) records the review failures,
latency, reported token use and unresolved current-source accuracy. Nine app-source
refresh candidates were prepared locally (three changed), with no automated
secret findings. They remain unapproved and unindexed. The accepted snapshots,
manifest and frozen evaluation file are unchanged. All three Search slots remain
occupied; no index was deleted, image published, public receipt bundled or app
activated. Runtime managed-identity/browser/rollback checks remain unperformed.

The post-fix local image rebuild, network-isolated HTTP smoke and all-layer
review passed (13 layers, 13,668 files), digest
`sha256:3cabd77acfc6e7dd9884aed48cebb4fe0b0b3bf4fc6e009cf4210cc55b0b21fb`.
Private evaluations/candidates remain excluded. No image publication occurred.
