# Practice questions

Try each scenario before opening the answer file. Select one answer for every question.

## 1. Protect writes or scale reads?

**Domain:** Resilience and performance

An Amazon RDS for PostgreSQL DB instance must recover automatically from an Availability Zone failure. The team will keep its DB-instance topology and does not need extra read capacity. Which option directly fits?

- **A.** Use an RDS Multi-AZ DB instance deployment
- **B.** Add a cross-Region read replica and send writes to it
- **C.** Create a manual snapshot and restore after each failure
- **D.** Add a same-Region read replica as the failover target

## 2. Keep private S3 traffic off NAT

**Domain:** Security, networking and cost

IPv4 instances in private subnets need same-Region access to S3 only. They need no internet egress, and no peered VPC or on-premises clients use this path. Which route is simplest and lowest cost?

- **A.** Add an S3 gateway VPC endpoint to the private route tables
- **B.** Send S3 traffic through a shared NAT gateway
- **C.** Create an S3 interface endpoint for every instance
- **D.** Assign public IPv4 addresses and route through an internet gateway

## 3. Serve private objects through CloudFront

**Domain:** Security and performance

A company serves public product images through CloudFront from an S3 REST origin. Unauthenticated direct S3 reads must be blocked, and no other identity needs bucket access. Viewers need no sign-in. Which setup fits?

- **A.** Enable S3 website hosting and make its bucket public
- **B.** Use a public bucket and rely on the distribution URL
- **C.** Add signed URLs to authenticate CloudFront to S3
- **D.** Use CloudFront OAC and scope the bucket policy to that distribution

## 4. Keep sessions when a target fails

**Domain:** Resilience and performance

An ALB sends a user to an EC2 target that stores session data only in local memory. If that target fails, the user loses the session. Which change addresses the failure?

- **A.** Enable longer ALB stickiness so the target keeps the session
- **B.** Increase the cookie lifetime and keep local session memory
- **C.** Move server-side session state to a shared store all targets can reach
- **D.** Cache the session in CloudFront so ALB can restore it

## 5. Make a retried order safe

**Domain:** Resilience and data integrity

A worker consumes standard SQS messages and updates an order ledger in one relational database. A message may arrive twice. Which approach prevents duplicate ledger effects?

- **A.** Write a processed flag first, then update the ledger in a separate commit
- **B.** Use a unique event ID and atomically record it with the ledger change; acknowledge after commit
- **C.** Increase visibility timeout and assume each message runs once
- **D.** Move to FIFO and rely on queue deduplication for permanent exactly-once effects

## 6. Keep the web tier serving after an AZ loss

**Domain:** Resilience and performance

A web tier must keep serving after one AZ fails, without waiting for new instances to launch. Which design meets the requirement most directly?

- **A.** Put an ALB in two AZs and keep one EC2 instance in one AZ
- **B.** Use an ALB and Auto Scaling across three AZs, ELB health checks, and enough survivor capacity already running
- **C.** Use three AZs and rely on launching replacements to restore required capacity
- **D.** Keep instances in three AZs and replace them only after CPU alarms

## 7. Choose recovery from tested RTO and RPO

**Domain:** Resilience and cost

Regional recovery targets are 30 minutes to restore service and at most 5 minutes of data loss. Scenario rehearsal results (recovery/data loss, minutes): backups 240/60, pilot light 45/2, warm standby 20/2, active-active 2/1. Active-active costs more than warm standby. Which strategy meets both limits at lowest tested cost?

**Scenario test results — fictional inputs supplied by this question, not AWS service guarantees or benchmarks.**

| Recovery strategy | Tested RTO | Tested RPO | Relative cost in scenario |
|---|---:|---:|---|
| Backup and restore | 240 min | 60 min | lowest |
| Pilot light | 45 min | 2 min | low |
| Warm standby | 20 min | 2 min | lower than active-active |
| Multi-Region active-active | 2 min | 1 min | highest |

- **A.** Backup and restore
- **B.** Pilot light
- **C.** Warm standby
- **D.** Multi-Region active-active
