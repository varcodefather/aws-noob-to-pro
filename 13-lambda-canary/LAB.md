# Hands-on lab: Lambda canary, measure, rollback

Time: 10–15 minutes. Python 3.10+ standard library only. All state lives in
`.lab.json` in current directory. This lab makes no AWS calls. Remove the file
or run `reset` to start again.

## Goal

Alias `live` starts on version 41. You route 10% of calls to v42, find a
successful-but-wrong checkout response, roll back, test fixed version 43, then
promote it. Version 42 applies postage twice. Lambda `Errors` would remain zero
because handler returns normally; lab measures incorrect checkout totals.

## 1. Start clean

```bash
python3 lab.py reset
python3 lab.py status
python3 lab.py test 41
```

Expected: `live: v41 only`. Test 41 passes all three baseline cases.

## 2. Sample canary traffic

```bash
python3 lab.py split 10
python3 lab.py status
python3 lab.py sample 10
python3 lab.py sample 1000
python3 lab.py sample 10 --seed 11
```

Seed 7 gives 3 calls to v42 out of 10, all wrong. At 1,000 calls, seed 7
routes 108 to v42 and 892 to v41; v42 is wrong on all 108. Seed 11 changes
10-call routing. Traffic weight is probability: small samples can deviate from
10%. `first routes` shows exact local choices. Commands persist alias state.

The modeled paid-shipping order totals $20 item + $5 postage. Correct total is
$25; v42 charges $30. Thus seed 7 samples yield $15 excess postage for 10
calls and $540 for 1,000. Overall wrong rates are 30% and 10.8%; v42's own
wrong rate is 100%. Compare per-version application outcomes to see bug clearly.

## 3. Roll back bad version

```bash
python3 lab.py rollback
python3 lab.py status
python3 lab.py sample 10
```

All calls now go to v41. Rollback removes secondary routing; it does not delete
published version 42.

## 4. Test versions before promotion

```bash
python3 lab.py promote 42
python3 lab.py test 42
python3 lab.py promote 42
python3 lab.py test 43
python3 lab.py status
```

First promotion attempt must be rejected because v42 has no test result. Test
matrix checks `$20 + $5`, `$20 with free shipping`, and `$40 + $5`. Version 42
fails paid-shipping totals, so promotion is rejected again. Version 43 fixes
postage calculation and passes all three. Test results persist in `.lab.json`.

## 5. Canary and promote fixed version

```bash
python3 lab.py split 10 --version 43
python3 lab.py sample 1000
python3 lab.py promote 43
python3 lab.py status
python3 lab.py sample 10
```

Version 43 should show zero wrong totals. Promotion only works after that
version's matrix passes. It moves `live` to v43 and removes weighted routing.

## Try next

Change `sample` seed; compare small and large samples. Run `reset`, then try
`promote 43` before testing. It must reject promotion. Inspect `.lab.json` to
see alias and test state persisted between processes.

## AWS mapping

Real Lambda aliases route probabilistically between published versions. Check
version-level outcomes with a custom business metric, such as
`IncorrectCheckoutTotals`, and include version as a dimension. Lambda
`Errors` measures invocation failures, not valid responses with wrong business
values. Real alias update and rollback use `update-alias`:

```bash
aws lambda update-alias \
  --function-name quote \
  --name live \
  --function-version 41 \
  --routing-config '{"AdditionalVersionWeights":{"42":0.1}}'
```

Rollback sends alias back to v41 and removes weighted version:

```bash
aws lambda update-alias \
  --function-name quote \
  --name live \
  --function-version 41 \
  --routing-config '{"AdditionalVersionWeights":{}}'
```

AWS docs: [weighted alias routing](https://docs.aws.amazon.com/lambda/latest/dg/configuring-alias-routing.html),
[Lambda metrics](https://docs.aws.amazon.com/lambda/latest/dg/monitoring-metrics-view.html),
[CodeDeploy Lambda rollouts](https://docs.aws.amazon.com/codedeploy/latest/userguide/deployment-steps-lambda.html).
