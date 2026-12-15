variable "region" {
  description = "AWS region for everything in this project. Mumbai keeps latency low for learners in India."
  type        = string
  default     = "ap-south-1"
}

variable "project" {
  description = "Short name used as a prefix for every resource (letters, digits and hyphens)."
  type        = string
  default     = "ra"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,15}$", var.project))
    error_message = "Use 2 to 16 lower-case letters, digits or hyphens, starting with a letter."
  }
}

variable "github_owner" {
  description = "GitHub organisation or user that owns the repository."
  type        = string
  default     = "deep-skills-network"
}

variable "github_repo" {
  description = "Repository whose workflows may assume the roles."
  type        = string
  default     = "openai-agents-sdk"
}

variable "budget_email" {
  description = "Email address that gets the budget alerts. AWS sends a confirmation mail first."
  type        = string

  validation {
    condition     = can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", var.budget_email))
    error_message = "Give a valid email address."
  }
}

variable "monthly_budget_usd" {
  description = "Monthly cost budget in USD. Alerts go out at 25% and 100% of it, and when the forecast passes it."
  type        = number
  default     = 20
}
