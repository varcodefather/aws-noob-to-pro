# Stop an S3 processing loop with an EventBridge rule

Process new CSV files from `lab-ingest` under `uploads/`. A function writes results to `output/` in the same bucket. Those results must stay out of the input stream.

## Run locally

Use Python 3.8+ from this folder. No packages or AWS account required.

```sh
python3 compare.py patterns/mistaken-or.json
```

Expect exit code 1 and three failures. A prefix and suffix in the same array are alternatives. The text file satisfies the prefix. The archive and output copies satisfy the suffix.

```sh
cp patterns/mistaken-or.json rule.json
nvim rule.json
```

Replace both objects inside the key array with `{"wildcard": "uploads/*.csv"}`. Save with Esc then `:wq` and Enter. Use any editor you like.

```sh
python3 compare.py rule.json
python3 compare.py rule.json --extra
python3 compare.py patterns/both.json --extra
python3 test_lab.py
```

Expect seven passes. Compare with [reference pattern](patterns/answer.json). The star can span slashes. The second pattern accepts .csv and .CSV, leaving mixed-case .Csv out. Try adding `incoming/*.csv` for a second supplier. Include a rejected output in your tests.

## Check with AWS

The Python helper models only this exercise. It uses Python fnmatch for these simple wildcards. Use the EventBridge service for production decisions. For an event bus rule, run these optional commands with a signed-in profile, configured region and `events:TestEventPattern` permission. Each fixture is a synthetic event. No rule or target gets created by these tests.

```sh
aws events test-event-pattern --event-pattern file://rule.json --event file://fixtures/upload.json
aws events test-event-pattern --event-pattern file://rule.json --event file://fixtures/output.json
```

Expect Result true then false. This checks matching only. Check bucket delivery, region, default bus, rule state and Lambda invocation permissions separately. Keep writes outside matching prefixes. Handle duplicate delivery in your code.

[EventBridge operators](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-create-pattern-operators.html) · [S3 event structure](https://docs.aws.amazon.com/AmazonS3/latest/userguide/ev-events.html) · [CLI reference](https://docs.aws.amazon.com/cli/latest/reference/events/test-event-pattern.html)
