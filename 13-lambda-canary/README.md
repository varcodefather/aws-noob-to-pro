# Lambda alias canary and rollback

[Follow the full workshop](LAB.md) with `python3 lab.py reset`. Use a fresh folder for the lab.

Run `python3 simulate.py`. Python 3.10+ uses only the standard library. No AWS account needed. This deterministic
local model sends calls through alias `live`: version 41 gets remaining traffic;
version 42 gets configured 10% weight. Version 42 has bug: it adds $5 postage
twice. Both versions return normally, so Lambda `Errors` stays zero. The script counts incorrect quotes locally. No money changes hands.

The simulator uses `random.Random(7)` separately for each sample. Its exact
results: 10 calls route 3 to v42 and 7 to v41; 3 totals wrong, $15 excess
postage. 1,000 calls route 108 to v42 and 892 to v41; 108 totals wrong, $540
excess postage. Each correct order costs $25; buggy order costs $30. Overall
incorrect-total rates are 30% and 10.8%, while v42 is wrong on 100% of its
calls. Aggregate rate hides how fully broken v42 is. Real Lambda weighted alias
routing is probabilistic, so actual sample counts vary; simulator fixes seed to
make this lesson repeatable.

## AWS setup and rollback

Try changing SEED in simulate.py from 7 to 11. Compare the two sample sizes.

The CLI examples below change real routing. Skip them for the local lab.
Use an isolated test function with two published versions, the same execution
role and matching dead-letter queue configuration. Substitute actual version
numbers. Here the existing alias `live` on `quote` points at version 41.
Call `quote:live` to use its weights. An unqualified call bypasses the alias.

```bash
aws lambda update-alias \
  --function-name quote \
  --name live \
  --function-version 41 \
  --routing-config '{"AdditionalVersionWeights":{"42":0.1}}'
```

Measure the business outcome, not only Lambda invocation failures. Emit a custom
metric such as `IncorrectCheckoutTotals` for each bad calculated total, with
version dimension, then alarm on nonzero v42 values. Lambda's `Errors` metric
tracks function invocation errors; successful invocation with incorrect
response is invisible to it. Lambda also exposes `ExecutedVersion` as a metric
dimension for alias invocations.

On detection, remove weighted routing and send alias traffic to v41:

```bash
aws lambda update-alias \
  --function-name quote \
  --name live \
  --function-version 41 \
  --routing-config '{"AdditionalVersionWeights":{}}'
```

Simulator demonstrates rollback locally; it does not call AWS, deploy code,
charge cards, or model CloudWatch alarm timing. For automated gradual deploys,
Lambda aliases can work with CodeDeploy and CloudWatch alarms.

AWS docs:

- [Weighted alias routing](https://docs.aws.amazon.com/lambda/latest/dg/configuring-alias-routing.html)
- [Lambda metrics and dimensions](https://docs.aws.amazon.com/lambda/latest/dg/monitoring-metrics-view.html)
- [CloudWatch metrics for Lambda](https://docs.aws.amazon.com/lambda/latest/dg/monitoring-metrics.html)
- [CodeDeploy Lambda deployments](https://docs.aws.amazon.com/codedeploy/latest/userguide/deployment-steps-lambda.html)
