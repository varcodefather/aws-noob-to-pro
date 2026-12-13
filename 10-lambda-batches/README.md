# Lambda and SQS batch failures

Run `python3 simulate.py` to see retry behavior without AWS or extra packages.
Run `python3 simulate.py --dedupe` to let kitchen reject duplicate original
order numbers and return existing ticket. Default run leaves that safeguard off.

Three messages enter one standard SQS batch. A is order #42. B's product
lookup fails once with an exception. C gets no attempt before exception ends
default handler loop. Lambda retries full batch, so A reaches kitchen again:

```text
Default attempts: AB -> ABC
Partial attempts: ABC -> B
```

In partial mode, handler catches per-record lookup error, continues to C, then
returns `batchItemFailures` containing B's actual SQS `messageId`. Event source
mapping must also have `ReportBatchItemFailures` enabled. The simulator prints
each invocation response. On default retry without `--dedupe`, kitchen issues
two tickets for order #42. With `--dedupe`, kitchen keys acceptance by original
order number and returns existing ticket. Message ID identifies SQS record for
Lambda retry response; order number identifies business operation for dedupe.

This models independent messages on a standard queue. For FIFO queues, stop at
first failure and report failed and unprocessed messages to preserve order.

The simulator deliberately replays the same messages in order. Standard SQS can redeliver in different batches and in a different order. This example uses an in-memory kitchen for one process. For a real service, enforce uniqueness durably and atomically at the operation that issues the ticket. A Lambda process can restart or run alongside other instances.

## AWS docs

- [Using Lambda with Amazon SQS](https://docs.aws.amazon.com/lambda/latest/dg/with-sqs.html)
- [Handling errors for an SQS event source in Lambda](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-errorhandling.html)
- [Reporting batch item failures](https://docs.aws.amazon.com/lambda/latest/dg/example_serverless_SQS_Lambda_batch_item_failures_section.html)
