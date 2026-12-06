# Diagnose an IAM access denied result

Use four controlled IAM Policy Simulator runs to compare an Allow, an implicit deny, an explicit deny, and a permissions boundary. This is original guided practice, not exam material.

## Prerequisites

- AWS CLI v2 and an already authenticated AWS profile.
- That profile already has `iam:SimulateCustomPolicy`. This lab makes no permission changes.
- Set profile and CLI endpoint region before running commands. Never include credential values in recordings or shared lesson files.
- Run commands from this directory. `AWS_DEFAULT_REGION` selects CLI endpoint region; it does not set the simulated request context.

```sh
export AWS_PROFILE='your-existing-profile'
export AWS_DEFAULT_REGION='ap-southeast-2'
```

## Run the four cases

Run the table view first. Add `details` to inspect the private path only, including matched statements, boundary result, and missing context fields.

```sh
bash simulate.sh baseline
bash simulate.sh wrong-region
bash simulate.sh deny
bash simulate.sh boundary

# Trace the private object decision
bash simulate.sh deny details
bash simulate.sh boundary details
```

## Expected results

All runs simulate `s3:GetObject` against synthetic `example-lab-bucket` object ARNs. `public/demo.txt` and `private/demo.txt` are placeholders; no S3 request is sent and no bucket or object must exist.

| Run | Supplied context `aws:RequestedRegion` | Public object | Private object | Reason |
|---|---|---|---|---|
| `baseline` | `ap-southeast-2` | `allowed` | `allowed` | Supplied identity policy Allow condition matches. |
| `wrong-region` | `us-east-1` | `implicitDeny` | `implicitDeny` | Allow condition does not match; no explicit Deny exists. |
| `deny` | `ap-southeast-2` | `allowed` | `explicitDeny` | Second supplied policy explicitly denies the private path. |
| `boundary` | `ap-southeast-2` | `allowed` | `implicitDeny` | Supplied boundary permits only public path. |

The wrong-region run changes only the supplied context value. `AWS_DEFAULT_REGION` stays `ap-southeast-2`; CLI endpoint region and simulated request-context region are separate inputs.

The boundary example caps permissions from the supplied identity policy. A permissions boundary does not grant access by itself. This is a scoped custom-policy exercise; it does not attach a boundary to your caller or evaluate that caller's policies.

## Scope and limits

The wrapper calls IAM `SimulateCustomPolicy` only. It creates no AWS resources, changes no account or principal policies, and makes no S3 calls. No cloud cleanup is needed; the JSON policy and context files are local fixtures.

The profile authenticates the simulator API call; it is not the simulated principal. Custom-policy simulation evaluates the policy documents, action, resource ARNs, and context supplied here. It does not prove that a live caller can read an object, that an object exists, or that an AWS request will return success. It does not automatically retrieve all policies that govern a real request. Real evaluation can include identity, resource, boundary, organization, endpoint, and other policy layers, plus request context and service behavior. Treat these results as diagnostic evidence, then inspect the actual caller, action, resource, context, and applicable policies.

## AWS references

- [IAM policy simulator overview and limitations](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_testing-policies.html)
- [SimulateCustomPolicy API](https://docs.aws.amazon.com/IAM/latest/APIReference/API_SimulateCustomPolicy.html)
- [Permissions for using the policy simulator](https://docs.aws.amazon.com/IAM/latest/UserGuide/permissions-required_policy-simulator.html)
- [IAM policy evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic_policy-eval-denyallow.html)
- [AWS CLI `simulate-custom-policy`](https://docs.aws.amazon.com/cli/latest/reference/iam/simulate-custom-policy.html)
