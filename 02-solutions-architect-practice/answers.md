# Answers and reasoning

Keep this file separate while attempting the questions. The final row uses fictional, scenario-supplied recovery test data, not AWS guarantees.

## 1. Protect writes or scale reads?

**Answer:** A

A — An RDS Multi-AZ DB instance deployment maintains a synchronous standby and manages failover. Cross-Region and same-Region read replicas replicate asynchronously; the latter serves reads and is not the standard Multi-AZ DB instance standby. Snapshot restore is a slower recovery path. The question specifically keeps the DB-instance topology; Multi-AZ DB clusters have different reader behavior.

**AWS sources:**
- [https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZSingleStandby.html](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZSingleStandby.html)
- [https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ReadRepl.html](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ReadRepl.html)

## 2. Keep private S3 traffic off NAT

**Answer:** A

A — An S3 gateway endpoint routes same-Region S3 traffic from the private subnet without a NAT gateway. NAT is for broader outbound access, an interface endpoint is unnecessary for this VPC-only path, and public addresses violate the private-subnet condition. The endpoint still needs correct route-table association and authorization policies.

**AWS sources:**
- [https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html)
- [https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-endpoints.html](https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-endpoints.html)
- [https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-pricing.html](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-pricing.html)

## 3. Serve private objects through CloudFront

**Answer:** D

D — Always-sign CloudFront OAC authenticates the distribution to the S3 REST origin; a bucket policy scopes access to that distribution and Block Public Access stays enabled. Signed URLs govern viewer access, not CloudFront-to-origin authentication. Website endpoints do not support OAC. Block Public Access does not revoke a separate IAM grant, which the scenario excludes.

**AWS sources:**
- [https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html)
- [https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-overview.html](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-overview.html)
- [https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html)

## 4. Keep sessions when a target fails

**Answer:** C

C — A shared server-side session store lets any replacement target continue the user's session. ALB stickiness preserves routing affinity while the target works; it cannot restore session data held only in a failed target's memory. A longer cookie changes duration, not state location, and CloudFront is not the application's session store.

**AWS sources:**
- [https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp06.html](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp06.html)
- [https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html)

## 5. Make a retried order safe

**Answer:** B

B — A stable event ID and ledger mutation committed in one relational-database transaction make duplicate deliveries safe; acknowledge the SQS message after commit. A separate write-first flag can strand the process between writes. Visibility timeout reduces concurrent reprocessing but doesn't eliminate duplicates. FIFO deduplication is not a permanent guarantee for business side effects.

**AWS sources:**
- [https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues-at-least-once-delivery.html](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues-at-least-once-delivery.html)
- [https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html)
- [https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html)
- [https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)

## 6. Keep the web tier serving after an AZ loss

**Answer:** B

B — The ALB and Auto Scaling group span matching AZs, the group uses ELB health checks, and enough capacity already runs in surviving zones. A leaves compute in one AZ; C waits for new launches; D relies on a CPU alarm rather than target health. Auto Scaling restores balance later, not instantly.

**AWS sources:**
- [https://docs.aws.amazon.com/autoscaling/ec2/userguide/disaster-recovery-resiliency.html](https://docs.aws.amazon.com/autoscaling/ec2/userguide/disaster-recovery-resiliency.html)
- [https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-add-az-console.html](https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-add-az-console.html)
- [https://docs.aws.amazon.com/autoscaling/ec2/userguide/health-checks-overview.html](https://docs.aws.amazon.com/autoscaling/ec2/userguide/health-checks-overview.html)
- [https://docs.aws.amazon.com/autoscaling/ec2/userguide/tutorial-ec2-auto-scaling-load-balancer.html](https://docs.aws.amazon.com/autoscaling/ec2/userguide/tutorial-ec2-auto-scaling-load-balancer.html)

## 7. Choose recovery from tested RTO and RPO

**Answer:** C

C — Using only the scenario's test results, warm standby recovers in 20 minutes and loses 2 minutes of data, meeting the 30-minute RTO and 5-minute RPO at lower cost than active-active. Backup-and-restore misses both; pilot light misses RTO; active-active also passes but costs more. Measurements are fictional inputs for this question, not general AWS performance promises.

**AWS sources:**
- [https://docs.aws.amazon.com/wellarchitected/latest/framework/rel13-bp01.html](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel13-bp01.html)
- [https://docs.aws.amazon.com/wellarchitected/latest/framework/rel13-bp02.html](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel13-bp02.html)
