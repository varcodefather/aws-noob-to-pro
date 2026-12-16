mock_provider "aws" {}

run "default_retention" {
  command = plan
  assert {
    condition     = aws_sqs_queue.orders.message_retention_seconds == 345600
    error_message = "Orders should be retained for four days."
  }
  assert {
    condition     = aws_sqs_queue.failed.message_retention_seconds >= aws_sqs_queue.orders.message_retention_seconds + 172800
    error_message = "Allow two extra days for investigating failures."
  }
}

run "longest_retention" {
  command = plan
  variables {
    retention_days = 12
  }
  assert {
    condition     = aws_sqs_queue.failed.message_retention_seconds == 1209600
    error_message = "Twelve days on orders should give fourteen days on failed."
  }
}

run "reject_thirteen_days" {
  command = plan
  variables {
    retention_days = 13
  }
  expect_failures = [var.retention_days]
}

run "reject_fractional_days" {
  command = plan
  variables {
    retention_days = 1.5
  }
  expect_failures = [var.retention_days]
}

run "minimum_retention" {
  command = plan
  variables {
    retention_days = 1
  }
  assert {
    condition     = aws_sqs_queue.orders.message_retention_seconds == 86400 && aws_sqs_queue.failed.message_retention_seconds == 259200
    error_message = "Expect one day on orders and three days on failed."
  }
}
