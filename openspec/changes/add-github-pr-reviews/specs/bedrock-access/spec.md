# Spec Delta

## MODIFIED Requirements

### Requirement: Model-only general-question answers
The general-question chat SHALL use only the selected model and supplied conversation context, without web search, external retrieval, or tool calls. The browser and documentation SHALL explain that chat answers are not verified against live sources.

#### Scenario: Current information question
- **WHEN** the owner asks about changing information
- **THEN** no search is initiated and the application does not claim live-source verification
