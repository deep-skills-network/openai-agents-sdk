# GitHub Actions gets short-lived AWS credentials through OIDC: no access keys are stored anywhere.
# Three roles, each trusted for exactly one kind of workflow run:
#   plan        - pull_request runs; reads everything, writes nothing but the state lock.
#   staging     - runs in the GitHub environment "staging"; may change only staging resources.
#   production  - runs in the GitHub environment "production" (you approve each run).
# A run in staging cannot assume the production role, and a pull request cannot assume either.

locals {
  repo         = "${var.github_owner}/${var.github_repo}"
  environments = toset(["staging", "production"])
  account_id   = data.aws_caller_identity.current.account_id
  partition    = data.aws_partition.current.partition
  arn_prefix   = "arn:${local.partition}"
  oidc_host    = "token.actions.githubusercontent.com"
}

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://${local.oidc_host}"
  client_id_list = ["sts.amazonaws.com"]
}

data "aws_iam_policy_document" "trust_plan" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:sub"
      values   = ["repo:${local.repo}:pull_request"]
    }
  }
}

data "aws_iam_policy_document" "trust_env" {
  for_each = local.environments

  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:sub"
      values   = ["repo:${local.repo}:environment:${each.key}"]
    }
  }
}

# ---------------------------------------------------------------- plan role

resource "aws_iam_role" "plan" {
  name                 = "${local.name_prefix}-gha-plan"
  description          = "terraform plan from pull requests in ${local.repo}"
  assume_role_policy   = data.aws_iam_policy_document.trust_plan.json
  max_session_duration = 3600
}

resource "aws_iam_role_policy_attachment" "plan_read" {
  role       = aws_iam_role.plan.name
  policy_arn = "${local.arn_prefix}:iam::aws:policy/ReadOnlyAccess"
}

data "aws_iam_policy_document" "plan_state" {
  statement {
    sid       = "ReadState"
    actions   = ["s3:ListBucket", "s3:GetObject"]
    resources = [aws_s3_bucket.state.arn, "${aws_s3_bucket.state.arn}/*"]
  }
  statement {
    sid       = "StateLockOnly"
    actions   = ["s3:PutObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.state.arn}/*.tflock"]
  }
  statement {
    sid       = "StateKey"
    actions   = ["kms:Decrypt", "kms:Encrypt", "kms:GenerateDataKey"]
    resources = [aws_kms_key.state.arn]
  }
}

resource "aws_iam_role_policy" "plan_state" {
  name   = "terraform-state"
  role   = aws_iam_role.plan.id
  policy = data.aws_iam_policy_document.plan_state.json
}

# ------------------------------------------- permissions boundary per environment
# Every role that the staging or production stack creates (for example the Lambda's
# execution role) must carry this boundary, so a deploy can never mint a role that is
# stronger than the app needs or that reaches the other environment.

data "aws_iam_policy_document" "boundary" {
  for_each = local.environments

  statement {
    sid       = "Logs"
    actions   = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${local.arn_prefix}:logs:${var.region}:${local.account_id}:log-group:/aws/lambda/${local.name_prefix}-${each.key}-*"]
  }
  statement {
    sid       = "RateLimitTable"
    actions   = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem"]
    resources = ["${local.arn_prefix}:dynamodb:${var.region}:${local.account_id}:table/${local.name_prefix}-${each.key}-*"]
  }
  statement {
    sid       = "Secrets"
    actions   = ["ssm:GetParameter", "ssm:GetParameters"]
    resources = ["${local.arn_prefix}:ssm:${var.region}:${local.account_id}:parameter/${local.name_prefix}/${each.key}/*"]
  }
  statement {
    sid       = "DecryptSecretsViaSsmOnly"
    actions   = ["kms:Decrypt"]
    resources = ["${local.arn_prefix}:kms:${var.region}:${local.account_id}:key/*"]
    condition {
      test     = "StringEquals"
      variable = "kms:ViaService"
      values   = ["ssm.${var.region}.amazonaws.com"]
    }
  }
  statement {
    #checkov:skip=CKV_AWS_356:Trace and metric writes do not support resource-level permissions.
    sid       = "Telemetry"
    actions   = ["xray:PutTraceSegments", "xray:PutTelemetryRecords", "cloudwatch:PutMetricData"]
    resources = ["*"]
  }
}

resource "aws_iam_policy" "boundary" {
  for_each    = local.environments
  name        = "${local.name_prefix}-${each.key}-boundary"
  description = "Ceiling for every role the ${each.key} stack creates"
  policy      = data.aws_iam_policy_document.boundary[each.key].json
}

# ------------------------------------------------------- apply roles (staging, production)

resource "aws_iam_role" "apply" {
  for_each             = local.environments
  name                 = "${local.name_prefix}-gha-${each.key}"
  description          = "terraform apply for ${each.key} from the GitHub environment ${each.key}"
  assume_role_policy   = data.aws_iam_policy_document.trust_env[each.key].json
  max_session_duration = 3600
}

resource "aws_iam_role_policy_attachment" "apply_read" {
  for_each   = local.environments
  role       = aws_iam_role.apply[each.key].name
  policy_arn = "${local.arn_prefix}:iam::aws:policy/ReadOnlyAccess"
}

data "aws_iam_policy_document" "apply" {
  for_each = local.environments
  #checkov:skip=CKV_AWS_111:Writes are limited to resources named for this environment; CloudFront and ECR login have no resource-level scope.
  #checkov:skip=CKV_AWS_356:CloudFront and ecr:GetAuthorizationToken only accept "*".
  #checkov:skip=CKV_AWS_109:IAM changes are limited by name prefix and a required permissions boundary.
  #checkov:skip=CKV_AWS_108:Reads of state and images are scoped to this project's bucket and repository.

  statement {
    sid       = "StateList"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.state.arn]
    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["envs/${each.key}/*"]
    }
  }
  statement {
    sid       = "StateObjects"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.state.arn}/envs/${each.key}/*"]
  }
  statement {
    sid       = "StateKey"
    actions   = ["kms:Decrypt", "kms:Encrypt", "kms:GenerateDataKey"]
    resources = [aws_kms_key.state.arn]
  }

  statement {
    sid       = "EcrLogin"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }
  statement {
    sid = "EcrImages"
    # Only staging pushes; production deploys the image staging already tested.
    actions = concat(
      ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer", "ecr:BatchCheckLayerAvailability",
      "ecr:DescribeImages", "ecr:GetRepositoryPolicy", "ecr:SetRepositoryPolicy"],
      each.key == "staging" ? ["ecr:InitiateLayerUpload", "ecr:UploadLayerPart",
      "ecr:CompleteLayerUpload", "ecr:PutImage"] : []
    )
    resources = [aws_ecr_repository.api.arn]
  }

  statement {
    sid       = "Lambda"
    actions   = ["lambda:*"]
    resources = ["${local.arn_prefix}:lambda:${var.region}:${local.account_id}:function:${local.name_prefix}-${each.key}-*"]
  }
  statement {
    sid     = "Buckets"
    actions = ["s3:*"]
    resources = [
      "${local.arn_prefix}:s3:::${local.name_prefix}-${each.key}-*",
      "${local.arn_prefix}:s3:::${local.name_prefix}-${each.key}-*/*",
    ]
  }
  statement {
    sid       = "Tables"
    actions   = ["dynamodb:*"]
    resources = ["${local.arn_prefix}:dynamodb:${var.region}:${local.account_id}:table/${local.name_prefix}-${each.key}-*"]
  }
  statement {
    sid       = "LogGroups"
    actions   = ["logs:*"]
    resources = ["${local.arn_prefix}:logs:${var.region}:${local.account_id}:log-group:/aws/lambda/${local.name_prefix}-${each.key}-*"]
  }
  statement {
    sid       = "Alarms"
    actions   = ["cloudwatch:PutMetricAlarm", "cloudwatch:DeleteAlarms", "cloudwatch:TagResource"]
    resources = ["${local.arn_prefix}:cloudwatch:${var.region}:${local.account_id}:alarm:${local.name_prefix}-${each.key}-*"]
  }
  statement {
    sid       = "CloudFront"
    actions   = ["cloudfront:*"]
    resources = ["*"]
  }

  statement {
    sid = "RolesOnlyWithBoundary"
    actions = ["iam:CreateRole", "iam:PutRolePolicy", "iam:AttachRolePolicy",
    "iam:PutRolePermissionsBoundary"]
    resources = ["${local.arn_prefix}:iam::${local.account_id}:role/${local.name_prefix}-${each.key}-*"]
    condition {
      test     = "StringEquals"
      variable = "iam:PermissionsBoundary"
      values   = [aws_iam_policy.boundary[each.key].arn]
    }
  }
  statement {
    sid = "RoleUpkeep"
    actions = ["iam:DeleteRole", "iam:DeleteRolePolicy", "iam:DetachRolePolicy", "iam:TagRole",
    "iam:UntagRole", "iam:UpdateRole", "iam:UpdateRoleDescription", "iam:UpdateAssumeRolePolicy"]
    resources = ["${local.arn_prefix}:iam::${local.account_id}:role/${local.name_prefix}-${each.key}-*"]
  }
  statement {
    sid       = "PassRoleToLambdaOnly"
    actions   = ["iam:PassRole"]
    resources = ["${local.arn_prefix}:iam::${local.account_id}:role/${local.name_prefix}-${each.key}-*"]
    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values   = ["lambda.amazonaws.com"]
    }
  }
  statement {
    sid       = "NeverDropTheBoundary"
    effect    = "Deny"
    actions   = ["iam:DeleteRolePermissionsBoundary"]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "apply" {
  for_each = local.environments
  name     = "deploy-${each.key}"
  role     = aws_iam_role.apply[each.key].id
  policy   = data.aws_iam_policy_document.apply[each.key].json
}
