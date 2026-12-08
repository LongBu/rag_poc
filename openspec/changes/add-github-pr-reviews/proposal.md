# Proposal

## Why

The existing app answers general questions. A dedicated pull request review lets the owner submit a GitHub PR URL and get findings grounded in the proposed changes.

## What Changes

- Add an owner-authenticated PR review flow to the existing React app and Flask API. Demonstrate it with an example GitHub.com PR accessible to the configured read-only credential.
- Retrieve changes through GitHub MCP and use Bedrock to report potential bugs, defensive security findings, and missing tests.
- Display AI-generated findings with severity, verified diff evidence, file and line where available, an explanation, and a suggested fix. Show the reviewed commit SHA and pin evidence links to the reviewed revisions. Show partial coverage and provider failures explicitly.
- Include Secrets Manager in the existing USD 5 monthly budget alert and define per-review inference limits.
- Keep review read-only. Comments, approvals, commits, and automatic fixes are outside this change.
- Demonstrate that Nova Micro can process three public PR diffs and return structured reviews. Record model-quality observations from the demonstration.

## Capabilities

### New Capabilities

- `github-pr-review` provides bounded MCP-backed retrieval and structured review findings.

### Modified Capabilities

- `bedrock-access` clarifies that the existing model-only restriction applies to general-question chat.
- `bedrock-cost-controls` extends the existing budget's service filter to cover the GitHub credential.

## Impact

React gains a review view. Flask gains a protected endpoint, an MCP client, and model response validation. Terraform adds the review route and backend-only GitHub credential access. Existing chat formats and behavior are preserved.
