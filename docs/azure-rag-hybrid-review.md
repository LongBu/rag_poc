# Hybrid retrieval comparison — approved third-slot comparison

The owner approved testing BM25/vector hybrid retrieval against the 18/20
vector-only baseline. Implementation and offline checks are complete. The owner approved the temporary third index slot after clarifying that the
two-generation rule was a project preference, not an Azure limit. No deletion is
authorized or needed. See the recorded live result below when available.

The updated runtime sends the independent current question as keyword text over passage content plus
its embedding in one Search request. Title/content/location are searchable; the
vector pool is 50 exhaustive cosine neighbors and the final fused evidence remains
at most four passages/8,000 code points. Semantic ranking is not enabled. Hybrid
RRF scores replace cosine-score filtering; the cutoff must be recalibrated and
frozen before held-out evaluation. RRF scores are relevance ranks, not confidence
that an answer is supported. Negative-answer and citation checks remain required.
Index format 3 rejects old vector-only schemas; chunk format 2 is unchanged.

## Exact proposed resource actions

1. Preserve both original vector baselines unchanged:
   `corpus-988cb55651e6a6f5-1795021848` (167 passages plus manifest) and
   `corpus-988cb55651e6a6f5-1795023277` (163 passages plus manifest; 18/20).
2. Create the inactive hybrid candidate in the third Free slot:
   `corpus-988cb55651e6a6f5-1795023963` (163 passages plus format-3 manifest).
3. Reuse saved compatible vectors and all 20 saved curated question vectors for
   live recall@4 and RRF cutoff inspection. No new embedding/chat calls, held-out
   queries, paid SKU, service deletion, app activation or registry publication.

The normal two-generation preference can be explicitly overridden with
`--allow-third-generation` for this approved comparison. The hard three-index
Free limit and aggregate storage checks remain enforced. Both existing live
manifest formats, fingerprints and counts were checked before publication.
Original records/schema remain backed up owner-only in ignored artifacts; the
backup does not authorize deleting either index. The machine-readable plan is
`backend/artifacts/rag-hybrid-plan.json`, recording the third-slot approval.

## Verification and remaining gates

- 424 backend tests pass with 100% statements/branches.
- App Terraform format/validate and 24 mocked tests pass, including low RRF cutoffs
  and rejection of negative cutoffs. No live Terraform changes were applied.
- The Linux/amd64 local image builds with the offline corpus gate.
- Frozen cases.json SHA-256 remains
  `59e5b4eb45060df36d69a6d3393a4c9e47b5a584457c6f88c67de2cb926e8763`.
- All 50 expected passages still validate; no held-out questions were queried.
- No new inference calls were made while preparing this hybrid change.

The indexed application snapshots describe the earlier implementation. Keep them
unchanged for this controlled comparison. Before eventual application activation,
refresh and manually review implementation documentation; explicitly version
acceptance data if a changed documented behavior invalidates an old expectation.
Never silently change the frozen comparison questions to improve scores.

Live acceptance task 6.4 remains open. No hybrid quality claim or activation is
permitted from mocked checks or the previous vector-only 18/20 result.

Final container HTTP smoke and all-layer/config/history review passed (13 layers,
13,668 files). Reviewed local image digest:
`sha256:18f57e96f6b75e0c1a6220d464e61ce860e7818385e4dcfbcf89a86cba2d2aa1`.
No image was published. OpenSpec strict validation and whitespace checks pass.


## Live comparison completed

The third index was created successfully. Both original indexes are preserved;
none was deleted or edited. Initial all-field hybrid ranking scored 18/20.
Vector-weight comparisons (0.25, 0.5, 2, 4) did not improve that count. Restricting
keyword ranking to passage content achieved 20/20 at default vector weight 1
(and also at weight 2); retain the simpler default weight 1.

The actual retrieval function independently confirmed 20/20 after applying the
curated-derived RRF cutoff 0.031513. At most four passages and 5,233 evidence
characters were returned in this run. No frozen questions, source snapshots or
evidence expectations changed. No new embedding calls, chat calls or held-out
queries were made; all vectors were reused. Calibrated settings, receipt and
query-profile freeze metadata remain in ignored owner-only artifacts.

All three Free index slots are now occupied. Do not attempt another generation
without reviewing slot cleanup. Full acceptance, updated implementation-source
review and app activation remain pending.

Final verification: all three indexes are present, with both baselines unchanged.
Aggregate provider-reported storage is 10,722,332 bytes, below the Free 50 MB limit.
The third-slot guard and content-only query pass 425 backend tests at 100%
statement/branch coverage. Local image smoke and all-layer review pass; current
reviewed digest is
`sha256:beca8ff29695956380859252794c362a77e69fb270e95bc99927b4c60094a408`.
The earlier image digests above are historical checks, not the latest image.
