# Small-team security checklist

For each check, record owner, evidence, and last-tested date. Use your own account or a lab. Redact identifiers and secrets from screenshots and tickets.

| Check | Evidence to collect | Owner | Last tested |
| --- | --- | --- | --- |
| 1. Inventory public exposure | List public load balancers, addresses, published ports, and security-group ingress. Record business reason for each public endpoint. | | |
| 2. Protect admin sign-in | Confirm AWS root MFA, no root access keys, named daily admin identities with MFA, and tested recovery access. Include email and identity provider admin. | | |
| 3. Limit privileges | Identify who can perform one necessary read and who can make a sensitive change. Verify least privilege, short-lived role credentials where supported, and a review date for vendor access. | | |
| 4. Keep database and management private | Confirm database lacks public reachability and permits its intended app path. Check with a working app query and a negative test from an owned, unauthorised lab path. Verify IPv4 and IPv6 exposure where used. | | |
| 5. Patch exposed systems first | Record installed build, vendor fix, update owner and deadline. Test health, logs and version after deployment. | | |
| 6. Retain only needed data | Review fields, exports and snapshots. Assign expiry where appropriate. Verify access rules and encryption for retained copies. | | |
| 7. Keep useful logs and test alerts | Identify who changed a rule and when. Send a test alert and record receipt. Check event types, retention, and which accounts can delete logs. | | |
| 8. Restore into a clean target | Record backup timestamp, restored environment, known-record check, app identity/query result, and time to usable service. Keep an isolated copy and practise the restore regularly. | | |
| 9. Verify urgent requests | Keep trusted contact details available independently of email. Practise a callback for payment changes or access resets. | | |
| 10. Practise first-hour response | Name incident lead and isolation owner. Rehearse preserving logs, recording decisions and reaching provider support. Assess reporting and notification duties for your organisation. | | |

Check [ASD guidance and ReportCyber](https://www.cyber.gov.au/guidance/help-during-a-cyber-security-incident) and [OAIC's breach response planning guide](https://www.oaic.gov.au/privacy/notifiable-data-breaches/preventing-preparing-for-and-responding-to-data-breaches/data-breach-preparation-and-response/part-2-preparing-a-data-breach-response-plan) for Australian incident response.
