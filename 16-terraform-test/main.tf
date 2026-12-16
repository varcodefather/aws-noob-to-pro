terraform {
  required_version = ">= 1.7.0, < 2.0.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

variable "retention_days" {
  type    = number
  default = 4
  validation {
    condition     = var.retention_days >= 1 && var.retention_days <= 12 && floor(var.retention_days) == var.retention_days
    error_message = "Use 1 to 12 whole days to leave two days for investigation."
  }
}

locals {
  day = 86400
}

resource "aws_sqs_queue" "failed" {
  name                      = "training-failed"
  message_retention_seconds = (var.retention_days + 2) * local.day
}

resource "aws_sqs_queue" "orders" {
  name                      = "training-orders"
  message_retention_seconds = var.retention_days * local.day
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.failed.arn
    maxReceiveCount     = 4
  })
}
