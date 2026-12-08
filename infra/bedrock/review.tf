variable "github_review_secret_arn" {
  description = "Full ARN of the existing Secrets Manager secret for PR review. Leave empty to disable reviews."
  type        = string
  default     = ""
  validation {
    condition     = var.github_review_secret_arn == "" || can(regex("^arn:aws:secretsmanager:us-east-1:[0-9]{12}:secret:[A-Za-z0-9/_+=.@-]+-[A-Za-z0-9]{6}$", var.github_review_secret_arn))
    error_message = "Provide a full Secrets Manager secret ARN in us-east-1."
  }
}

resource "aws_apigatewayv2_route" "review" {
  api_id               = aws_apigatewayv2_api.chat.id
  route_key            = "POST /review"
  target               = "integrations/${aws_apigatewayv2_integration.chat.id}"
  authorization_type   = "JWT"
  authorizer_id        = aws_apigatewayv2_authorizer.owner.id
  authorization_scopes = ["chat/query"]
}

resource "aws_apigatewayv2_route" "review_preflight" {
  api_id             = aws_apigatewayv2_api.chat.id
  route_key          = "OPTIONS /review"
  target             = "integrations/${aws_apigatewayv2_integration.chat.id}"
  authorization_type = "NONE"
}

resource "aws_lambda_permission" "review" {
  for_each      = toset(["POST", "OPTIONS"])
  statement_id  = "Allow${each.key}Review"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.chat.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.chat.execution_arn}/$default/${each.key}/review"
}

resource "aws_iam_role_policy" "review_secret" {
  count = var.github_review_secret_arn == "" ? 0 : 1
  role  = aws_iam_role.lambda.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = [var.github_review_secret_arn]
    }]
  })
  lifecycle {
    precondition {
      condition     = split(":", var.github_review_secret_arn)[4] == data.aws_caller_identity.current.account_id
      error_message = "The GitHub review secret must belong to the deployment account."
    }
  }
}
