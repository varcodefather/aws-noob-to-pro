# Practice questions

Try each question before checking the separate answer file. Select exactly the number requested.

## 1. Who patches the application?

**Domain:** Security and compliance  
**Select:** 1

A company runs its own web application on Amazon EC2. Under the shared responsibility model, which task belongs to the customer?

- **A.** Replacing a failed physical host
- **B.** Patching the application installed on the instance
- **C.** Securing the AWS data centre building
- **D.** Maintaining power to AWS server racks

## 2. What changes with a managed database?

**Domain:** Security and compliance  
**Select:** 1

A team moves a self-managed database from Amazon EC2 to an Amazon RDS DB instance. Which task does Amazon RDS perform for the underlying database host?

- **A.** Deciding which staff may read business records
- **B.** Classifying the sensitivity of customer data
- **C.** Deciding the business retention policy
- **D.** Maintaining and patching the underlying operating system

## 3. Give an application temporary access

**Domain:** Security and compliance  
**Select:** 1

An application on Amazon EC2 must read a specific S3 bucket. The team wants temporary credentials and minimal permissions. Which approach best fits?

- **A.** Associate an IAM role with the instance and grant the required bucket access
- **B.** Embed an administrator user access key in the application
- **C.** Use the AWS account root user access keys
- **D.** Make the bucket public so the application needs no credentials

## 4. Protect the root identity

**Domain:** Security and compliance  
**Select:** 2

A team is securing a standalone AWS account. Which TWO practices fit AWS guidance for root protection and routine administrative access?

- **A.** Share the root password with every administrator
- **B.** Create root access keys for daily automation
- **C.** Protect root sign-in with multi-factor authentication
- **D.** Turn off activity logging to reduce visibility of the root identity
- **E.** Use appropriate federated or role-based access for routine administration

## 5. Separate failure locations

**Domain:** Cloud concepts  
**Select:** 1

Two web servers run in one Availability Zone. The team wants location isolation within its existing AWS Region. Which concept provides that separation?

- **A.** Two instance sizes in the same zone
- **B.** Two tags applied to the servers
- **C.** Different Availability Zones within the Region
- **D.** A second AWS account without changing server locations

## 6. Capacity follows demand

**Domain:** Cloud concepts  
**Select:** 1

An application needs more compute capacity during busy periods and less during quiet periods. Which cloud characteristic describes adjusting capacity with that demand?

- **A.** Elasticity
- **B.** Data durability
- **C.** Physical security
- **D.** Data classification

## 7. Change the spending model

**Domain:** Cloud concepts  
**Select:** 1

A retailer wants to avoid buying physical servers upfront for uncertain future demand. Which cloud advantage directly addresses that goal?

- **A.** Removing all responsibility for the application
- **B.** Guaranteeing every workload costs less than its on-premises equivalent
- **C.** Fixing capacity permanently at the level purchased today
- **D.** Trading upfront infrastructure investment for consumption-based spending

## 8. Object, block or file?

**Domain:** Cloud technology and services  
**Select:** 1

An application stores uploaded photographs as objects and retrieves them through an object API. It does not need a mounted file system or a virtual disk. Which service fits?

- **A.** Amazon EBS
- **B.** Amazon S3
- **C.** Amazon EFS
- **D.** Amazon FSx for Windows File Server

## 9. Run a function after an upload

**Domain:** Cloud technology and services  
**Select:** 1

A team wants a function to run in response to an S3 upload event. It wants AWS to manage the underlying servers. Which service directly fits this event-driven function model?

- **A.** Amazon EC2
- **B.** Amazon EKS
- **C.** AWS Lambda
- **D.** Amazon EBS

## 10. Who changed the security group?

**Domain:** Cloud technology and services  
**Select:** 1

An administrator needs the AWS management API event and caller identity for a security group rule change yesterday. Which service provides the relevant account activity event history?

- **A.** AWS CloudTrail
- **B.** CloudWatch metric alarms
- **C.** AWS Pricing Calculator
- **D.** An EC2 Auto Scaling policy

## 11. Let workers pull queued jobs

**Domain:** Cloud technology and services  
**Select:** 1

A producer must place jobs in a durable queue so workers can pull them when ready. Which service most directly provides this queue?

- **A.** Amazon SNS
- **B.** Amazon S3
- **C.** CloudWatch metric alarms
- **D.** Amazon SQS

## 12. Does an email alert stop spending?

**Domain:** Billing pricing and support  
**Select:** 1

A team configures an AWS Budgets cost threshold with an email notification only. What should it expect when the alert condition is met?

- **A.** Every billable resource in the account is immediately stopped
- **B.** A notification; the email alone does not stop billable resources
- **C.** A guaranteed final bill equal to the budget target
- **D.** An exact real-time estimate from AWS Pricing Calculator
