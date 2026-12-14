# CloudWatch M out of N alarms

Run `python3 simulate.py`. Python standard library only. Simulator uses six
complete one-minute Sum datapoints: `1, 6, 2, 7, 1, 0`. A datapoint breaches
when checkout error count is at least 5.

With 2 of 3, alarm enters `ALARM` at minute 4: window `[6, 2, 7]` has two
breaches. At minute 5, window `[2, 7, 1]` has one, so state returns to `OK`.
Alarm enters only once. Strict 3 of 3 never alarms on this sequence. First
state decision waits for full three-minute window; this local model uses
complete data only.

## AWS alarm settings

For a custom metric, configure:

- Namespace: `Checkout`
- Metric name: `CheckoutErrors`
- Statistic: `Sum`
- Period: `60` seconds
- Threshold: `GreaterThanOrEqualToThreshold`, `5`
- EvaluationPeriods: `3`
- DatapointsToAlarm: `2`
- TreatMissingData: choose based on metric meaning

Try changing the third value in `COUNTS` from 2 to 5 and run the script again.
At minute four, [6, 5, 7] now trips both alarms. Exactly five qualifies.

The simulator creates no resources. Configuring an alarm in AWS can incur charges.
For email notifications, choose an SNS topic with a confirmed subscription.
Add separate actions for entering ALARM and returning to OK.

Alarm evaluates each one-minute aggregate. M out of N means at least M of the
last N datapoints must breach; breaches need not be consecutive. The simulator
is a teaching model, not CloudWatch's full evaluation algorithm.

Missing data is not automatically zero. CloudWatch supports `breaching`,
`notBreaching`, `ignore`, and `missing` (default). For sparse error-count
metrics, `notBreaching` can mean no reported errors; use a separate metric or
alarm to detect broken telemetry if silence could mean metric publishing
failed. With `missing`, all-missing evaluation can produce `INSUFFICIENT_DATA`.
CloudWatch may retrieve more points than N and apply configured treatment only
when there are too few real points, so real state transitions can differ from
this complete-data simulator.

AWS docs:

- [Create an alarm from a metric graph](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/create_alarm_metric_graph.html)
- [Alarm evaluation](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/alarm-evaluation.html)
- [Missing data treatment](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/alarms-and-missing-data.html)
- [PutMetricAlarm API](https://docs.aws.amazon.com/AmazonCloudWatch/latest/APIReference/API_PutMetricAlarm.html)
