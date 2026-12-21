# Copy these into GitHub (see docs/deployment/aws.md, "Wire up GitHub").

output "aws_region" {
  value = var.region
}

output "tf_state_bucket" {
  value = aws_s3_bucket.state.bucket
}

output "aws_plan_role_arn" {
  value = aws_iam_role.plan.arn
}

output "aws_deploy_role_arn" {
  description = "One per GitHub environment: set AWS_DEPLOY_ROLE_ARN in each environment."
  value       = { for env, role in aws_iam_role.apply : env => role.arn }
}

output "ecr_repository_url" {
  value = aws_ecr_repository.api.repository_url
}

output "permissions_boundary_arn" {
  value = { for env, policy in aws_iam_policy.boundary : env => policy.arn }
}
