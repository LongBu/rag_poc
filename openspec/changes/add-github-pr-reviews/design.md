# Design

## Context

The owner-authenticated React and Flask app uses Cognito, API Gateway, Lambda Web Adapter, and Bedrock. Lambda times out at 25 seconds and API Gateway at 26 seconds. Chat uses a distinct history contract and a 512-token output cap.

## Goals / Non-Goals

Keep the initial review synchronous and preserve the chat API and storage behavior. The review handles one pull request in a GitHub.com repository accessible to the configured credential per submission. GitHub write actions and full-repository reviews are outside the initial scope.

## Decisions

- Add `POST /review` with `{url}` plus preflight. Reuse the owner checks, exact-origin CORS, and API Gateway JWT scope. Use a dedicated React view within the authenticated app. Chat can continue to use its existing request and data model.
- Target the official GitHub remote read-only MCP endpoint via Streamable HTTP. Parse the submitted URL into owner, repository, and PR number. The backend calls the configured endpoint and permits only `pull_request_read` metadata and diff methods. Backend-controlled calls keep the model outside tool selection and keep user URLs out of outbound destinations. Verify the deployed endpoint and tool contract with fixtures and an authorized smoke test. [GitHub MCP server](https://github.com/github/github-mcp-server)
- Use a server-side fine-grained token with read-only access to selected repositories approved by the operator for sending PR diffs to Bedrock. Store it in Secrets Manager outside Terraform state and grant Lambda access to the configured secret ARN only. Send the token only to the fixed HTTPS GitHub MCP origin and reject redirects. Keep review disabled when the credential is absent.
- Verify the canonical base repository identity from GitHub PR metadata before retrieving the diff and recheck it alongside the revisions after retrieval. A missing identity, mismatched repository, or inaccessible PR stops the review.
- Apply a shared review deadline below the 25-second Lambda limit with stage-specific timeouts and no automatic inference retry. Bound retrieved bytes, parsed files, prompt size, output tokens, and finding count. Use safe complete hunks within the budget, and report known omissions and unverified coverage. Capture base and head revisions before reading changes and recheck after retrieval. If revisions changed, reject the result. Derive valid file and side-specific line ranges from the exact reviewed hunks, including deleted lines where present. Use a file-only reference when the issue is file-wide.
- Reuse Bedrock with a separate review prompt and output budget. Send labeled, bounded diff content as data. Request JSON and validate findings in Python, including category, severity, and bounded explanation and fix text. Derive a short evidence excerpt from the verified diff location, or verify that a model-proposed excerpt matches the reviewed file and any cited lines. A file-level finding still needs evidence from that file. Invalid JSON fails the request. Omitted invalid findings produce an explicit partial result. Render findings as inert text, label them AI-generated, and display the canonical PR identity and coverage.

- Return the reviewed head SHA and display it beside the findings. Build GitHub evidence links from verified repository identity, commit SHA, diff-side path, and any verified line range. Head-side references use the reviewed head. Old-side references use the actual old comparison revision and path, which may differ from the base branch tip or the new filename. Only emit links for verified repository revisions. Keep the excerpt and location visible if a link cannot be verified. Never take link destinations from model output or fall back to a moving branch.

## Review costs and limits

After MCP retrieval and revision checks, return a distinct no-changes result
for a successful empty diff before calling Bedrock. React displays “No changes
to review.” Reserve “No findings identified in the reviewed scope” for a
non-empty diff that was analyzed. Retrieval failures and skipped or truncated
content retain their error or partial-coverage states.

Target at most 10,000 estimated input tokens for the full review prompt.
Enforce a separate byte limit on retrieved and submitted data and omit whole
hunks when the estimated token budget is exhausted. Use model-specific
counting when supported. Keep the byte limit as a backstop and disclose when
the token count is estimated. Enforce a hard 1,024-output-token limit and
allow one inference call per submission. The chat limit stays at 512 tokens.

At the existing Nova Micro rates, 10,000 input and 1,024 output tokens cost
about USD 0.000493 per review for inference. With 15 seconds billed at 512 MB,
one HTTP API request, and one secret read, 1,000 reviews cost about USD 0.62
in variable charges. One stored GitHub secret adds USD 0.40 per month, for
about USD 1.02 total before credits, taxes, preflight, and existing hosting,
logging, and transfer. These are planning assumptions. Measure deployed
reviews before treating them as a forecast.
[AWS Secrets Manager pricing](https://aws.amazon.com/secrets-manager/pricing/)

Include `AWS Secrets Manager` in the shared project's USD 5 monthly cost
budget. Keep actual-cost email thresholds at 50%, 80%, and 100%. Confirm
the service filter on the deployed budget. These alerts do not cap spending.

## Risks / Trade-offs

- Large or binary diffs and truncated provider responses limit coverage. Label the analyzed scope so an empty result cannot be mistaken for full coverage.
- PRs can contain misleading instructions or accidentally committed secrets. Keep tools out of the model context and minimize submitted code. Exclude credentials, raw diffs, and findings from application logs, SDK debug logs, and payload tracing. Verify that Bedrock text invocation logging is disabled in the deployment account and region before the live smoke test.
- A synchronous single pass can time out or miss findings. Fail visibly and allow manual retry. Measure representative execution before changing deployment timeouts or introducing background jobs.
- Remote provider or model output can change. Mock protocol and schema failure cases, then verify compatibility against a known PR before rollout.

## Evaluation

Use the known example PR for integration acceptance. Repository visibility
is outside the acceptance criteria. The implementation needs no visibility
gate or private-repository setup and verification.

On an authorized public test PR, capture a review, then push a commit that
shifts its cited lines while keeping the original finding visible. Open the
original evidence link and verify it still lands on the earlier revision and
matching excerpt. Verify a fresh review reports the new head SHA.

The live proof of concept used GitHub's read-only MCP server with
[example PR #1](https://github.com/LongBu/MCP_Pull_Request_Test/pull/1).
The `get` response included `base.repo.full_name`, `base.sha`, and
`head.sha`. The `get_diff` response supplied the diff, and Nova Micro
returned a JSON finding for `src/anagrams.py:8` using 249 input tokens and
110 output tokens. The suggested fix needed tighter character validation.
The credential determines which repositories are accessible.

[Example PR #2](https://github.com/LongBu/MCP_Pull_Request_Test/pull/2)
returned a successful MCP response with zero diff bytes. Use it to smoke-test
the no-changes path alongside PR #1.

Use three small, commit-pinned public PR diffs to demonstrate that Nova Micro can
return schema-valid review results within the existing deadline and 1,024-output-token
cap. Include a diff that yields multiple complete findings. Supply only the PR
diff as repository context. Record the revisions, output tokens, elapsed time,
stop reason, and observed misses or false positives. Treat those quality
observations as findings for follow-up. The integration acceptance criterion is
that the selected diffs can be evaluated and yield structured results within
the existing limits.

## Migration Plan

Provision the GitHub token separately, deploy the scoped secret access and protected routes, then publish the React build. Verify a known PR produces findings and GitHub remains unchanged. Disable the review by removing its configured secret reference or roll back the review route and frontend together.
