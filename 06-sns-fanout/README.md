# SNS fanout lab

Publish one application event to an SNS standard topic. SNS delivers a separate copy to billing and warehouse SQS standard queues. Python 3 and AWS CLI v2 required. Helper uses Python standard library and AWS CLI only; it never starts a shell.

## Scope and cost

Lab creates one standard SNS topic, two standard SQS queues, and two SQS subscriptions. Queues retain messages for one hour and explicitly use SQS-managed encryption. Queue policies allow `sqs:SendMessage` from this exact topic ARN and `LAB_ACCOUNT_ID` only. No filter policies, DLQs, SNS HTTP/email/SMS subscriptions, KMS keys, compute, or IAM resources. SNS and SQS requests and SNS-to-SQS data transfer can incur charges; transfer is charged at Internet transfer rates even within one Region. Monthly request free allowances depend on account-wide usage; no zero-bill guarantee. See [SNS pricing](https://aws.amazon.com/sns/pricing/) and [SQS pricing](https://aws.amazon.com/sqs/pricing/). `down` removes only journaled, tagged resources.

## Prepare

Set profile and account in environment. Account must be 12 digits and match selected profile. Region is fixed to `ap-southeast-2`.

```sh
export AWS_PROFILE=your-intended-profile
export LAB_ACCOUNT_ID=123456789012
python3 lab.py up
python3 lab.py status
python3 lab.py policy
```

The helper journals generated names before creates, then stores each returned ARN/URL/subscription ARN immediately. Journal and delivery proof use mode 0600 and stay local. Queue and topic mutations require exact ARN/name plus `Project` and `RunId` ownership tags. Create ambiguity keeps journal for exact-name recovery; cleanup does not list or delete unrelated account resources.

## Fanout and acknowledgements

Initial subscriptions use raw delivery. Publish one fixed order event with a selectable event ID; each queue receives its own SQS `MessageId`. Read each queue separately:

```sh
python3 lab.py publish --event-id order-1042
python3 lab.py read billing
python3 lab.py read warehouse
```

The default read path prints the raw JSON event. Helper then deletes that received SQS message and labels this as a demo acknowledgement. No billing or warehouse business work runs. One queue's read/delete does not remove the other queue's copy. An empty two-second long poll is not proof of global emptiness.

## SNS envelope

Toggle warehouse subscription to SNS envelope delivery, publish again, and inspect its wrapped notification:

```sh
python3 lab.py envelope
python3 lab.py publish --event-id order-1043
python3 lab.py read warehouse
python3 lab.py read billing
python3 lab.py status
```

Warehouse body now contains an SNS notification JSON wrapper; its `Message` field contains application event JSON. Output labels a selected-field envelope projection (`Type`, `MessageId`, `TopicArn`, `Message`) and decoded application event, while omitting irrelevant signature and certificate fields. Output distinguishes `SQSMessageId` from `SNSMessageId`. Billing stays raw. The helper acknowledges each read and keeps local proof records without receipt handles. This command changes subscription delivery mode only; it does not install a consumer or filter messages.

## Cleanup

```sh
python3 lab.py down
```

Cleanup verifies tags and endpoints, unsubscribes only the two journaled endpoints, deletes the owned topic and queues, and polls for absence up to 90 seconds. A mode-0600 cleanup receipt is written before local journal removal. Journal stays if cleanup cannot confirm every deletion.
