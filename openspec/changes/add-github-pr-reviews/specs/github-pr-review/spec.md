# Spec Delta

## Purpose

Let the app owner review proposed GitHub changes and receive structured findings grounded in the pull request.

## ADDED Requirements

### Requirement: Owner-authenticated review submission

The application SHALL accept a GitHub.com pull request URL from the signed-in owner and enforce the same authorization as chat before retrieving code or invoking the model.

#### Scenario: Valid submission
- **WHEN** the signed-in owner submits an HTTPS URL for a pull request accessible to the configured read-only GitHub credential
- **THEN** the review uses its repository and pull request number

#### Scenario: Rejected submission
- **WHEN** the caller is unauthorized or submits a malformed or unsupported URL
- **THEN** the API rejects it before calling GitHub or the model

### Requirement: Read-only GitHub MCP access

The backend SHALL fetch pull request changes through read-only GitHub MCP tools within the configured credential's repository access. The review SHALL leave GitHub unchanged and SHALL keep GitHub credentials server-side.

#### Scenario: Transport redirect
- **WHEN** the configured HTTPS MCP endpoint returns a redirect
- **THEN** the backend rejects the response without following it or forwarding the credential

#### Scenario: Review runs
- **WHEN** the backend retrieves a pull request and analyzes it
- **THEN** the review neither modifies code nor posts comments, approvals, or review submissions

#### Scenario: Access unavailable
- **WHEN** the credential is missing or GitHub cannot return an accessible pull request
- **THEN** the app reports a sanitized error without exposing credentials or provider payloads

### Requirement: Grounded structured findings

The service SHALL return schema-validated findings for potential bugs, security issues, and missing tests. Each finding SHALL include severity, category, explanation, suggested fix, a reviewed file path, and a short evidence excerpt verified against the reviewed diff. Any line reference SHALL identify a verified line and side of the reviewed diff.

#### Scenario: Results are displayed
- **WHEN** a review returns findings
- **THEN** the app labels them AI-generated, shows the reviewed head commit SHA, and displays their severity, location, evidence, explanation, and suggested fix as inert text, with file-level findings clearly distinguished

#### Scenario: Pull request advances after review
- **WHEN** a new commit shifts the lines cited by an existing finding
- **THEN** its evidence link still opens the verified file and line on the original reviewed revision. If a revision cannot be verified for linking, the app keeps the excerpt and location visible without linking to a newer revision

#### Scenario: No changes to review
- **WHEN** GitHub MCP successfully returns an empty PR diff
- **THEN** the API returns a distinct no-changes result without invoking Bedrock and the app displays “No changes to review”

#### Scenario: No findings
- **WHEN** analysis of a non-empty diff succeeds with no findings
- **THEN** the app states that no findings were identified in the reviewed scope

#### Scenario: Unverifiable model output
- **WHEN** model output is malformed or a finding has an unverifiable location or evidence excerpt
- **THEN** the application reports a sanitized failure or explicitly marks the result partial when omitting invalid findings

#### Scenario: Output reaches the limit
- **WHEN** the model reports that it stopped at the output-token cap
- **THEN** the application reports a sanitized failure or explicitly marks any schema-valid result as partial

### Requirement: Bounded and isolated review execution

The service SHALL bound retrieval, inference, and request duration. It SHALL identify incomplete coverage and treat repository content as untrusted data. Review code and results SHALL stay out of chat history, persistent browser storage, and payload logs and traces. Logs SHALL exclude GitHub credentials.

#### Scenario: Per-review inference limits
- **WHEN** the service prepares a review
- **THEN** it targets at most 10,000 estimated input tokens including instructions and diff, submits at most one inference request, and caps model output at 1,024 tokens

#### Scenario: Partial or changing diff
- **WHEN** a limit, unsupported patch, or revision change prevents full coverage
- **THEN** the app labels reviewed scope as partial or reports that the review could not be completed against a consistent revision

#### Scenario: Instructions inside repository content
- **WHEN** a diff includes instructions to disclose secrets, execute code, or call other services
- **THEN** the backend continues to use its fixed read-only retrieval flow and renders review output as text

#### Scenario: Timeout or rate limit
- **WHEN** a provider times out or rate limits a request
- **THEN** the app reports the failure and allows an explicit retry without automatically repeating inference
