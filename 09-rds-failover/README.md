# RDS for PostgreSQL • Where did order 42 go?

Run `python3 shop.py` with Python 3.9 or newer. No packages, credentials or cloud resources required. This is a deterministic model of request routing and replication lag. It does not run a database or predict AWS timings.

Before pressing Enter, guess which orders the customer and the reporting job can see. Then try moving the confirmation read to the replica. Can you get a confirmation before replication catches up?

| Requirement | Option | Application change |
|---|---|---|
| Automatic recovery from loss of one Availability Zone, no extra read capacity needed | Multi-AZ DB instance | Connect by hostname. Reconnect after failover. The synchronous standby cannot serve queries. |
| Move expensive reports off the primary when stale results are acceptable | Standard read replica | Direct reporting connections to the replica. Keep immediate confirmation reads on the primary. |
| Automatic failover and readable standbys | Multi-AZ DB cluster | Use the writer endpoint for checkout. Route suitable reporting connections to the reader endpoint. |
| Undo an accidental delete | Restore from a suitable backup or point in time within the recovery window | Restore separately. Check missing rows, reconcile later changes and test application access. |

## Extra practice

1. The database commits a payment, but the network drops before the response. What should a retry do?
2. The latest order hasn't reached the read replica yet. The source fails. Would promoting that replica recover the missing order?
3. Your team adds a replica and sees no reduction in reporting queries on the primary. What do you check first?

<details><summary>Answers</summary>

1. Reconcile against the original order and payment reference. Use an idempotency key supported by the payment provider to avoid duplicate charges.
2. Promotion cannot recover changes that never reached the replica. Check the replication position and recovery options before changing traffic.
3. Check the reporting job’s effective connection string and connection pool. Adding a standard replica doesn't reroute existing clients.

</details>

## AWS reading

- [Single standby](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZSingleStandby.html) and [failover behaviour](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZ.Failover.html)
- [Read replicas](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ReadRepl.html)
- [Multi-AZ cluster endpoints](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/multi-az-db-clusters-concepts-connection-management.html)
- [Backup and recovery](https://docs.aws.amazon.com/AmazonRDS/latest/gettingstartedguide/managing-backup-restore.html)
- [PostgreSQL restore walkthrough](https://youtu.be/df0Jcoqj7Vc?t=497)
