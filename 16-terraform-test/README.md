# Catch an SQS retention bug with Terraform tests

Run these from this folder. Terraform 1.7+ supports mocked providers. Initialisation downloads HashiCorp AWS provider. This lab uses a mocked provider and plan-only runs. Leave AWS credentials unset. Do not run apply.

```sh
terraform init -backend=false
terraform validate
terraform test
```

Start with five passing checks. Edit main.tf, then run validate and test after each change.

1. Replace `(var.retention_days + 2) * local.day` with `var.retention_days * local.day`. Schema validation succeeds. Default retention test catches missing buffer.
2. Try `6 * local.day`. Default now passes. Twelve-day input reveals hard-coded fix.
3. Restore original expression. Change variable upper bound from 12 to 13. Test expecting input rejection now fails.
4. Restore 12 and rerun. Confirm five passes.

Standard SQS queues preserve original enqueue time when messages move to dead-letter queue. This example sets two extra days as local team policy. SQS maximum retention is 14 days. Mock tests check our configuration. They do not establish live delivery, access or redrive behaviour.

[Mock provider](https://developer.hashicorp.com/terraform/language/tests/mocking) · [Test syntax](https://developer.hashicorp.com/terraform/language/tests) · [Standard queue retention](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html)

## Follow-up exercise

Allow three extra days for investigation. Write tests for the new maximum accepted input and first rejected input before changing main.tf. Check the minimum case and default margin too. Each run in this file uses a mock provider. That setting belongs to Terraform test and does not carry over to ordinary plans or applies.
