# Step Functions Standard order workflow lab

Run from this directory:

```bash
python3 lab.py success
python3 lab.py retry
python3 lab.py unsafe
python3 lab.py decline
python3 lab.py outage
```

Python 3.9+ standard library only. Lab reads `workflow.asl.json`; no AWS calls,
packages, account, or network. Local interpreter supports this file's Task,
Retry, Catch, Choice, Succeed, and Fail fields. It is an illustrative model,
not AWS Step Functions runtime. Retry delays print but do not sleep.

## Scenarios

- `success`: one capture; Choice sends approved order to fulfillment.
- `retry`: payment captures $25, then reply is lost. Retry reuses `orderId` as
  idempotency key; second task call reuses first capture.
- `unsafe`: same lost reply, but task payload omits stable key. Retry captures
  again. Two task calls create two captures.
- `decline`: `PaymentDeclined` skips Retry, Catch stores error at `$.payment`,
  and Choice routes order to cancellation.
- `outage`: `TransientError` occurs before capture. Retry waits 1 then 2
  illustrative seconds. After two retries, Catch routes error to manual review.

Output stays short for terminal use. Input is fixed to `order-42`, amount `$25`.

## Workflow design

`workflow.asl.json` starts at `ChargePayment`. Its `Retry` matches
`TransientError`, with `IntervalSeconds: 1`, `BackoffRate: 2`, and
`MaxAttempts: 2` (two retries after first attempt). `Catch` handles
`PaymentDeclined` and remaining errors. It writes error details to
`$.payment`, then `RoutePayment` uses guarded `Choice` rules:

- approved status -> `FulfillOrder`
- `PaymentDeclined` -> `RejectOrder`
- other caught error -> `ManualReview`
- unexpected result -> `UnexpectedPaymentResult`

Standard Workflows use exactly-once execution semantics unless ASL configures
`Retry`. Retry can run Task again; it cannot make payment effect and task
response atomic. A charge may succeed before timeout or lost reply. Payment
service must make operation idempotent with stable business key such as
`orderId`, and return existing charge for duplicate key. This is separate from
Step Functions execution-name idempotency. In-memory ledger models payment
service behavior only.

The file contains ASL definition, not state machine configuration. Choose
`STANDARD` when creating a real state machine; workflow type is selected
separately. Replace example Lambda ARN before deployment. To try zero retries,
copy `lab.py` and `workflow.asl.json` to a scratch folder, set its
`MaxAttempts` to `0`, and run `python3 lab.py outage` there. It should go from
first error to `ManualReview` without retry delays.

In that same copy, run `python3 lab.py retry` with zero retries. You should
see one capture and manual review. Restore `MaxAttempts` to 2 and run it
again. This time the second call returns the existing charge and the order
ships. Each command starts a new in-memory ledger. Fulfilment, rejection
and manual review are terminal labels only. No messages or orders are sent.

AWS docs:

- [Standard and Express workflow types](https://docs.aws.amazon.com/step-functions/latest/dg/choosing-workflow-type.html)
- [Retry and Catch error handling](https://docs.aws.amazon.com/step-functions/latest/dg/concepts-error-handling.html)
- [Choice state](https://docs.aws.amazon.com/step-functions/latest/dg/state-choice.html)
- [Amazon States Language](https://docs.aws.amazon.com/step-functions/latest/dg/concepts-amazon-states-language.html)
