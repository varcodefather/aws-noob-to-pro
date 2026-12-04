# Answers and reasoning

Keep this file separate while attempting the questions. Answer letters match the options in [Practice questions](practice-questions.md).

## 1. Who patches the application?

**Answer:** B

The customer owns software it installs on EC2. Physical host, facility and rack power are AWS infrastructure duties.

**Why the alternatives do not fit:** Physical host, facility and rack power are AWS infrastructure duties.

**AWS sources:**
- [https://aws.amazon.com/compliance/shared-responsibility-model/](https://aws.amazon.com/compliance/shared-responsibility-model/)

## 2. What changes with a managed database?

**Answer:** D

RDS manages maintenance and patching for its underlying database host. The business still sets data access, classification and retention rules.

**Why the alternatives do not fit:** The business still sets data access, classification and retention rules.

**AWS sources:**
- [https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_UpgradeDBInstance.Maintenance.html](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_UpgradeDBInstance.Maintenance.html)
- [https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.html](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.html)

## 3. Give an application temporary access

**Answer:** A

An EC2 role supplies temporary workload credentials; scope its policy to required bucket actions. Admin or root keys are long-lived and excessive; public access removes the intended control.

**Why the alternatives do not fit:** Admin or root keys are long-lived and excessive; public access removes the intended control.

**AWS sources:**
- [https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_switch-role-ec2.html](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_switch-role-ec2.html)
- [https://docs.aws.amazon.com/IAM/latest/UserGuide/root-user-best-practices.html](https://docs.aws.amazon.com/IAM/latest/UserGuide/root-user-best-practices.html)

## 4. Protect the root identity

**Answer:** C, E

MFA protects root sign-in; federated or role-based identities suit routine administration. Shared root passwords, daily root keys and disabling logs weaken control or visibility.

**Why the alternatives do not fit:** Shared root passwords, daily root keys and disabling logs weaken control or visibility.

**AWS sources:**
- [https://docs.aws.amazon.com/IAM/latest/UserGuide/root-user-best-practices.html](https://docs.aws.amazon.com/IAM/latest/UserGuide/root-user-best-practices.html)

## 5. Separate failure locations

**Answer:** C

Different Availability Zones give separate infrastructure locations within one Region. Instance size and tags do not relocate servers; another account alone changes no location.

**Why the alternatives do not fit:** Instance size and tags do not relocate servers; another account alone changes no location.

**AWS sources:**
- [https://docs.aws.amazon.com/whitepapers/latest/aws-overview/global-infrastructure.html](https://docs.aws.amazon.com/whitepapers/latest/aws-overview/global-infrastructure.html)

## 6. Capacity follows demand

**Answer:** A

Elasticity means increasing capacity when demand rises and reducing it when demand falls. Durability, physical security and classification address different needs.

**Why the alternatives do not fit:** Durability, physical security and classification address different needs.

**AWS sources:**
- [https://docs.aws.amazon.com/autoscaling/ec2/userguide/what-is-amazon-ec2-auto-scaling.html](https://docs.aws.amazon.com/autoscaling/ec2/userguide/what-is-amazon-ec2-auto-scaling.html)

## 7. Change the spending model

**Answer:** D

Consumption-based spending avoids buying all uncertain future capacity upfront. It does not remove application duties or guarantee lower cost; fixed capacity misses the stated flexibility.

**Why the alternatives do not fit:** It does not remove application duties or guarantee lower cost; fixed capacity misses the stated flexibility.

**AWS sources:**
- [https://docs.aws.amazon.com/whitepapers/latest/aws-overview/six-advantages-of-cloud-computing.html](https://docs.aws.amazon.com/whitepapers/latest/aws-overview/six-advantages-of-cloud-computing.html)
- [https://aws.amazon.com/compliance/shared-responsibility-model/](https://aws.amazon.com/compliance/shared-responsibility-model/)

## 8. Object, block or file?

**Answer:** B

S3 provides object storage and an object API. EBS is block storage; EFS and FSx provide file interfaces.

**Why the alternatives do not fit:** EBS is block storage; EFS and FSx provide file interfaces.

**AWS sources:**
- [https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html)
- [https://docs.aws.amazon.com/ebs/latest/userguide/what-is-ebs.html](https://docs.aws.amazon.com/ebs/latest/userguide/what-is-ebs.html)
- [https://docs.aws.amazon.com/efs/latest/ug/whatisefs.html](https://docs.aws.amazon.com/efs/latest/ug/whatisefs.html)
- [https://docs.aws.amazon.com/fsx/latest/WindowsGuide/what-is.html](https://docs.aws.amazon.com/fsx/latest/WindowsGuide/what-is.html)

## 9. Run a function after an upload

**Answer:** C

Lambda runs event-driven functions while AWS manages underlying compute. EC2 and EKS are compute platforms with different operating models; EBS stores blocks.

**Why the alternatives do not fit:** EC2 and EKS are compute platforms with different operating models; EBS stores blocks.

**AWS sources:**
- [https://docs.aws.amazon.com/lambda/latest/dg/welcome.html](https://docs.aws.amazon.com/lambda/latest/dg/welcome.html)
- [https://docs.aws.amazon.com/eks/latest/userguide/what-is-eks.html](https://docs.aws.amazon.com/eks/latest/userguide/what-is-eks.html)

## 10. Who changed the security group?

**Answer:** A

CloudTrail provides account management event history and caller context. CloudWatch alarms monitor metrics; Pricing Calculator estimates; Auto Scaling changes capacity.

**Why the alternatives do not fit:** CloudWatch alarms monitor metrics; Pricing Calculator estimates; Auto Scaling changes capacity.

**AWS sources:**
- [https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-user-guide.html](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-user-guide.html)
- [https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/WhatIsCloudWatch.html](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/WhatIsCloudWatch.html)
- [https://docs.aws.amazon.com/pricing-calculator/latest/userguide/what-is-pricing-calculator.html](https://docs.aws.amazon.com/pricing-calculator/latest/userguide/what-is-pricing-calculator.html)
- [https://docs.aws.amazon.com/autoscaling/ec2/userguide/what-is-amazon-ec2-auto-scaling.html](https://docs.aws.amazon.com/autoscaling/ec2/userguide/what-is-amazon-ec2-auto-scaling.html)

## 11. Let workers pull queued jobs

**Answer:** D

SQS is a pull-based queue for workers. SNS publishes notifications to subscribers; S3 stores objects; metric alarms monitor conditions.

**Why the alternatives do not fit:** SNS publishes notifications to subscribers; S3 stores objects; metric alarms monitor conditions.

**AWS sources:**
- [https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/welcome.html](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/welcome.html)
- [https://docs.aws.amazon.com/sns/latest/dg/welcome.html](https://docs.aws.amazon.com/sns/latest/dg/welcome.html)
- [https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html)
- [https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/WhatIsCloudWatch.html](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/WhatIsCloudWatch.html)

## 12. Does an email alert stop spending?

**Answer:** B

An email-only budget notification alerts the team; it does not stop resources. Budgets actions require separate configuration; a target is not a guaranteed bill, and Pricing Calculator is not a real-time meter.

**Why the alternatives do not fit:** Budgets actions require separate configuration; a target is not a guaranteed bill, and Pricing Calculator is not a real-time meter.

**AWS sources:**
- [https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html)
- [https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-controls.html](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-controls.html)
- [https://docs.aws.amazon.com/pricing-calculator/latest/userguide/what-is-pricing-calculator.html](https://docs.aws.amazon.com/pricing-calculator/latest/userguide/what-is-pricing-calculator.html)
