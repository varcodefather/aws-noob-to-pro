# SQS retries lab

Build two tagged SQS standard queues in `ap-southeast-2`, send fixed sample messages, and observe visibility timeout, redelivery count, and dead-letter routing. Python 3 and AWS CLI v2 required. Script uses only Python standard library and AWS CLI; no `shell=True`.

## Scope and cost

Lab creates two queues only: one main queue and one DLQ. Main queue uses 120-second visibility timeout and two-second long polling; DLQ retains messages for 86,400 seconds. Both queues explicitly enable SQS-managed server-side encryption. Lab creates no IAM resources, KMS keys, compute, buckets, or other AWS resources. SQS requests and applicable data transfer can incur AWS charges. This lab cannot guarantee a zero bill. Delete queues with `down` when finished.

## Prepare

Select profile outside script. Script requires `AWS_PROFILE` and `LAB_ACCOUNT_ID`, then checks caller identity against that intended account before AWS operations. Region is fixed to `ap-southeast-2`. Never put credentials in lab directory.

```sh
export AWS_PROFILE=your-intended-profile
export LAB_ACCOUNT_ID=YOUR_12_DIGIT_ACCOUNT_ID
python3 lab.py up
python3 lab.py status
```

Script stores a mode-0600 local journal with generated run UUID, exact queue names and URLs, and current plus previous delivery receipt handles. Journal file is ignored by Git. Keep it until `down` confirms both queues gone. If `up` stops partway, inspect `status`, then run `down`; do not delete queues manually while journal still points to them. Mutations and cleanup require matching queue ARN and `Project` plus `RunId` tags from journal. Cleanup never purges queues. `status` shows visible, in-flight, and delayed counts, visibility timeout, SSE-SQS state, and redrive policy.

## Positive-message lifecycle

Send one static valid JSON order message (`demo-1042`). First receive reports `MessageId`, body, and `ApproximateReceiveCount=1`; lab saves latest receipt handle locally. Long visibility timeout gives time for manual steps; `expire` immediately releases it.

```sh
python3 lab.py send
python3 lab.py receive
python3 lab.py expire
python3 lab.py receive
python3 lab.py delete
```

`expire` calls `ChangeMessageVisibility` with timeout zero, making current delivery available immediately. Second receive prints `SameMessageId` and `ReceiptHandleChanged`, then saves newest handle. `delete` uses that current handle. Receipt handles change on each delivery; use most recent one. A receive with no message after two-second long poll is not proof that queue is globally empty: SQS standard queues use distributed, at-least-once delivery and a message can be returned more than once or temporarily not returned.

## Dead-letter lifecycle

Send fixed valid JSON message (`demo-1043`) with unsupported `schemaVersion=999` to main queue. Receive twice, using `expire` between receives. With `maxReceiveCount=2`, next receive count exceeds configured threshold and SQS moves message to DLQ asynchronously. Check main and DLQ with `status`, then receive from DLQ.

```sh
python3 lab.py send --poison
python3 lab.py receive
python3 lab.py expire
python3 lab.py receive
python3 lab.py expire
python3 lab.py receive
python3 lab.py status
python3 lab.py receive --dlq
python3 lab.py delete --dlq
```

DLQ movement and approximate queue counts are asynchronous. If final main receive returns empty before redrive completes, repeat `receive` after a short pause; an empty result after two-second long poll is not proof of global emptiness. DLQ receive also reports `DeadLetterQueueSourceArn`. Receive count is approximate delivery metadata. Standard queue processing remains at-least-once, so application handlers need to tolerate duplicate messages. Lab source retention is one hour and DLQ retention one day. Keep DLQ retention longer than source retention. SQS standard queue enqueue timestamp does not reset on transfer.

## Cleanup

```sh
python3 lab.py down
```

Cleanup checks ownership tags and account, deletes only exact queue URLs recorded or safely recovered from journal, then polls for `QueueDoesNotExist` for up to 90 seconds. Before removing journal, `down` writes mode-0600 `cleanup-receipt.json` with run UUID and confirmed deleted queue names. Journal stays if deletion cannot be confirmed. Do not remove journal until you have resolved any reported failure.

References: [Visibility timeout](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html) · [Dead-letter queues](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html)
