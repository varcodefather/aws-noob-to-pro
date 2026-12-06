# Private subnet route lab

This lab shows how each subnet's associated route table determines whether an S3 gateway endpoint route is present. It configures routes only. It sends no S3 or application traffic and does not prove connectivity, permissions, or NAT savings.

## Requirements

- AWS CLI v2 and an existing authenticated AWS profile with permission to create and manage VPCs, subnets, route tables, S3 gateway endpoints, and the read operations used for verification and ownership checks.
- Region defaults to `ap-southeast-2`; set `AWS_DEFAULT_REGION` to another supported Region only if you also want that Region's S3 endpoint service.
- Python 3 standard library only. No boto3 dependency.
- Set `AWS_CLI` only when needed to point at an executable absolute path on this host.

The helper uses `AWS_PROFILE` from your shell and never reads or prints credential values. It calls STS `GetCallerIdentity` to bind its local journal to the current account. Stop if required access is missing; do not change account controls for this lab.

## Create and inspect lab

Run from this directory:

```sh
export AWS_PROFILE='your-existing-profile'
export AWS_DEFAULT_REGION='ap-southeast-2'
python3 lab.py up
source lab.env
python3 lab.py status
```

`up` creates one tagged VPC (`10.66.0.0/16`), two empty `/24` private subnets in separate Availability Zones, and two custom route tables. Each subnet gets its own table. The S3 gateway endpoint starts associated with `SPARE_RT` only, leaving `APP_RT` without the endpoint route.

`status` reads current AWS state and prints actual route rows for `APP_RT` and `SPARE_RT`: destination CIDR or prefix list, target, and route state. It also prints each table's actual subnet association IDs and the endpoint's route-table associations. It does not invent expected output. After setup, both tables should show their subnet association; the S3 prefix-list route should appear only in `SPARE_RT`. Human-readable status is the default; use `python3 lab.py status --json` for structured evidence.

## Move the endpoint route

```sh
source lab.env
aws ec2 modify-vpc-endpoint --vpc-endpoint-id "$ENDPOINT" \
  --add-route-table-ids "$APP_RT" --remove-route-table-ids "$SPARE_RT"
python3 lab.py status
```

`python3 lab.py fix` performs the same `ModifyVpcEndpoint` request to add `APP_RT` and remove `SPARE_RT`, then checks live state. AWS adds the S3 prefix-list route to the app table and removes it from the spare table. This demonstrates route configuration only; no packet is sent and no S3 access is tested.

## Clean up

```sh
python3 lab.py down
```

The helper deletes only exact resource IDs in its local journal, in dependency order: recorded gateway endpoint, recorded subnet-route-table associations, recorded subnets, recorded custom route tables, then the recorded VPC. It re-describes exact IDs and records a cleanup receipt before clearing the journal. It never searches by tag to delete resources and never deletes a default VPC or its default route table. Ownership tags and current account are checked before each mutation.

The helper writes `lab-state.json` and shell-quoted `lab.env` as mode `0600`. Both contain resource identifiers; state also contains account ID. `.gitignore` excludes them and their temporary write files. `up` refuses to overwrite either. If setup or cleanup fails, the journal stays in place for retry with `python3 lab.py down`; do not remove the journal until cleanup completes.

## Resources and charges

The lab creates no EC2 instances, NAT gateways, internet gateways, Elastic IPs, S3 buckets or objects, interface endpoints, or flow logs. VPC, subnet, and route-table setup adds no resource traffic. S3 gateway endpoints have no additional endpoint charge. NAT charges and potential S3 processing savings are outside this route-only lab; no NAT is created and no savings are measured.

## Model NAT charges locally

```sh
python3 cost.py
python3 cost.py --s3-gb 0
```

This uses Sydney zonal NAT list rates checked 6 December 2026, stored in `nat-rates.json` with original AWS Price List products in `nat-price-source.json`. Defaults: two gateways, 720 hours each and 200 GB processed. The NAT subtotal is US$84.96 hourly plus US$11.80 processing, or US$96.76 before credits and tax. If NAT stays for other egress, only the modeled S3 processing component is avoided. Removing otherwise-unused NAT gateways also removes their hourly component. Public IPv4, cross-AZ transfer, internet transfer and S3 charges are excluded; this is not account billing output. The calculator makes no network calls.

## AWS references

- [Gateway endpoints for Amazon S3](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html)
- [Gateway endpoint route behavior](https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-endpoints.html)
- [Subnet route tables](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-route-tables.html)
- [Route priority](https://docs.aws.amazon.com/vpc/latest/userguide/route-tables-priority.html)
- [AWS CLI `modify-vpc-endpoint`](https://docs.aws.amazon.com/cli/latest/reference/ec2/modify-vpc-endpoint.html)
- [AWS CLI `describe-route-tables`](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-route-tables.html)
