# DynamoDB conditional seat claim

Run `python3 simulate.py`. Python 3.10+ with standard library only. No AWS account, external packages or payments required.

Two customers race for last concert seat A12 at show `gig-7`. Table has one
simple partition key: `pk = "gig-7#A12"`. First simulation stages both reads
before writes: Alice and Bob each see no item, then Bob's unconditional
`PutItem` overwrites Alice. Second simulation models an atomic conditional
`PutItem`: Alice wins `attribute_not_exists(pk)`, and Bob gets rejected.

Alice's retry with same request ID finds her saved successful request and
returns prior result. New request ID does not make the occupied seat available;
conditional write rejects it. Request ID supports recognizing same operation;
seat ownership remains guarded by conditional write. Exercise verifies owner.
No payments happen.

## Boto3 shape

For DynamoDB table with string partition key `pk`, conditional claim looks like:

```python
table.put_item(
    Item={
        "pk": "gig-7#A12",
        "customer": "Alice",
        "request_id": "alice-req-1",
    },
    ConditionExpression="attribute_not_exists(pk)",
    ReturnValuesOnConditionCheckFailure="ALL_OLD",
)
```

Handle `ConditionalCheckFailedException` separately from other SDK errors.
The optional `ALL_OLD` setting asks DynamoDB to return the item at the time the
condition failed. Compare its key, authenticated customer and request ID on
the server. Decode DynamoDB attribute values first if your SDK returns them in
wire format. Only return the original confirmation when all three match.
Keep other customers’ details private. A request ID alone proves no identity.

This local exercise models one Region with no cancellation or expiry. It
stages the order of events in memory. It does not exercise the AWS SDK or
implement durable request history. Use a separate durable record if retries
must still be recognised after a booking is deleted.

AWS docs:

- [DynamoDB condition expressions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpressions.html)
- [Boto3 Table.put_item](https://docs.aws.amazon.com/boto3/latest/reference/services/dynamodb/table/put_item.html)
- [DynamoDB PutItem API](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_PutItem.html)
