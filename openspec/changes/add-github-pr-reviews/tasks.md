# Tasks

## 1. Backend review

- [x] 1.1 Add a protected Flask review route and strict GitHub.com PR URL parsing. Test valid inputs, invalid hosts and paths, authorization gates, preflight, and chat regressions without network calls.
- [x] 1.2 Verify the live read-only GitHub MCP metadata and diff contract with the authorized example PR. Record the repository identity and revision fields and confirm the diff can be passed to Nova Micro.
- [x] 1.3 Add the Python MCP client and lock its dependencies with uv. Test the fixed read-only endpoint and tool methods, canonical repository identity before diff retrieval, credential isolation on redirects, identity rechecks, revision consistency, bounded diff parsing, coverage reporting, and sanitized handling of credentials, upstream errors, rate limits, and timeouts.
- [x] 1.4 Add the Bedrock review prompt and validated findings response. Test that a successful empty MCP diff returns a distinct no-changes result without invoking Bedrock. Test the 10,000 estimated input-token budget, byte backstop and whole-hunk omissions, one inference call, and 1,024-output-token cap. Test schema and severity validation, verified evidence excerpts, line and diff-side checks, and commit-pinned links derived from verified repository metadata, empty and partial results, truncated and malformed model output, misleading instructions in diff fixtures, redacted logs and traces, and the shared deadline. Run the exact backend coverage gate.

## 2. Browser review

- [x] 2.1 Add the authenticated PR review view, API validation, pending and retry states, and findings labeled AI-generated with verified locations, evidence, and coverage. Display the reviewed head SHA and render commit-pinned evidence links. Test old-side and head-side locations, missing links, rendering as text, distinct no-changes and no-findings messages, and partial results, stale requests, sign-out clearing, and independence from chat persistence. Run the exact frontend coverage and build gates.

## 3. Deployment and verification

- [x] 3.1 Add Terraform review and preflight routes and optional access to a single existing secret ARN. Include AWS Secrets Manager in the existing alert budget. Test authorization, Lambda invocation boundaries, secret access, and budget filters and thresholds in Terraform mocks. Document GitHub credential setup, repository credential scope, approval to send diffs to Bedrock, and payload logging restrictions, review limits, cost assumptions, and failure behavior.
- [x] 3.2 Build the Linux Lambda ZIP and run adapter smoke checks. After approval, review a saved deployment plan and verify Bedrock text invocation logging is disabled and smoke-test an authorized GitHub PR through the deployed browser. Confirm PR #1 findings match the diff and PR #2 displays “No changes to review” without a Bedrock invocation. Verify timing fits the request budget, chat still works, and GitHub remains unchanged. Verify the AWS Secrets Manager filter in the live budget and record actual review token usage and duration.
- [x] 3.3 Evaluate three commit-pinned public PR diffs with Nova Micro. Demonstrate a schema-valid review for each snapshot and a response with multiple complete findings within the existing deadline and 1,024-output-token cap. Record the revisions, output tokens, stop reason, elapsed time, and observed quality limitations in [the evaluation results](evaluation.md).
- [x] 3.4 With authorization to push to a public test PR, capture a review and push a commit that shifts its cited lines. Verify the original link opens the earlier commit and matching excerpt, and a fresh review displays the new head SHA.

Deployment smoke test on 2026-12-08. The owner confirmed invocation logging was
disabled in the Bedrock console. PR #1 returned verified evidence pinned to
`97552465919b239da6a1548c4ec5b418eae9eb18`; the cited return statement matched
line 10 at that revision. The deployed review at 16:58:50 UTC returned HTTP 200
in 5.03 seconds as measured in the browser. The 16:58 UTC CloudWatch bucket for
Nova Micro had one invocation, 521 input tokens, and 268 output tokens.
PR #2 returned `no_changes` with zero reviewed hunks. The backend test verifies
that this response exits before inference. The deployed owner chat returned 4
for 2 + 2. The live USD 5 budget included AWS Secrets Manager.

Evidence-link check on 2026-12-08. With authorization, PR #1's test branch
advanced to `33a1883ce04100d4239e49d36dccdb30932d3342` after a blank line was
inserted above the function. The original pinned return statement remained at
line 10 and moved to line 11 at the new revision. GitHub served both source lines
at their respective commits, and the owner's fresh deployed review displayed
the new head SHA. The review's empty-input claim contradicted its own
explanation, which correctly said that an empty list returns an empty list.

The completed task 3.3 uses the integration criterion above. The evaluation report
records the earlier model-quality criterion and its results for follow-up.
