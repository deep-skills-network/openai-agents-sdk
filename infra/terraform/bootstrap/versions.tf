# Bootstrap stack: run once by a human with admin credentials, from a laptop.
# It creates what every later stack needs: the Terraform state bucket, the GitHub
# OIDC trust and its three roles, the image registry and the budget alerts.
# Its own state stays local (terraform.tfstate here, git-ignored): it cannot live in
# a bucket it creates. Keep a copy somewhere safe; see docs/deployment/aws.md.

terraform {
  required_version = ">= 1.10.0" # use_lockfile on the S3 backend needs 1.10+

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = var.region

  default_tags {
    tags = {
      project    = var.project
      managed_by = "terraform"
      stack      = "bootstrap"
    }
  }
}

data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}
