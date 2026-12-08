# Spec Delta

## MODIFIED Requirements

### Requirement: Configurable budget notifications
Terraform SHALL create a monthly USD cost budget covering Bedrock, Lambda, API Gateway, Cognito, S3, CloudFront, CloudWatch, and AWS Secrets Manager with a positive configurable amount defaulting to USD 5 and a required email recipient. It SHALL configure actual-cost alerts at 50%, 80%, and 100%, excluding credits and refunds from tracked usage costs.

#### Scenario: Review budget configuration
- **WHEN** the default Terraform plan is reviewed with a valid notification email
- **THEN** it shows a USD 5 monthly cost budget covering the application service set, including AWS Secrets Manager, and all three email notification thresholds

#### Scenario: Invalid budget inputs
- **WHEN** the budget is zero or negative, or the notification recipient is absent or malformed
- **THEN** configuration validation rejects the inputs before creating resources
