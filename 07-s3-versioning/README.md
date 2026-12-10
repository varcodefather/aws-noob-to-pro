# S3 versioning recovery lab

Upload two benign JSON versions of one object, hide the key with a delete marker, then restore the prior current version. Python 3 and AWS CLI v2 required. Helper uses Python standard library and AWS CLI only.

## Scope and cost

Lab creates one uniquely named S3 bucket under `vcf-s3-recovery-`. It enables all four S3 Block Public Access settings, bucket versioning, and a `Project` plus `RunId` ownership tag. Only `settings.json` is written. No IAM, compute, policy, or public access resources are created. S3 requests and storage can incur charges; this lab cannot guarantee a zero bill. `down` removes only this journaled bucket and its exact known versions.

## Prepare

Choose intended AWS profile and account through environment. Account must be 12 digits and match AWS STS identity; region is fixed to Sydney.

```sh
export AWS_PROFILE=your-intended-profile
export LAB_ACCOUNT_ID=123456789012
python3 lab.py up
python3 lab.py status
```

`up` writes a private mode-0600 `.lab-state.json` beside `lab.py` before bucket creation. Journal stores exact generated bucket name, canonical owner ID, version IDs, and operation state; it stores no credentials. It can move with the lab directory, including to a guest VM. Keep it for `down`. Never delete a bucket until `verify_bucket` ownership checks pass.

S3 recommends waiting 15 minutes after first enabling versioning before writing objects. The helper records versioning enable epoch and refuses both uploads before full 15-minute window. Use `status` to check remaining time; no bucket or object operation needed during wait.

## Create and overwrite versions

After wait reaches zero, upload fixed JSON versions to same key:

```sh
python3 lab.py original
python3 lab.py overwrite
python3 lab.py versions
python3 lab.py read-current
python3 lab.py read-original
```

Both writes return distinct S3 `VersionId` values. `versions` displays version IDs and latest flags. `read-current` performs an ordinary current-key GET; `read-original` GETs the exact baseline version ID.

Reference AWS CLI equivalents for the same operations (replace placeholders with this lab's bucket and recorded IDs):

```sh
aws s3api put-object --bucket LAB_BUCKET --key settings.json --body original.json --content-type application/json
aws s3api put-object --bucket LAB_BUCKET --key settings.json --body updated.json --content-type application/json
aws s3api list-object-versions --bucket LAB_BUCKET --prefix settings.json
aws s3api get-object --bucket LAB_BUCKET --key settings.json current.json
aws s3api get-object --bucket LAB_BUCKET --key settings.json --version-id ORIGINAL_ID original.json
```

These raw examples are reference only; do not run them alongside the helper workflow. Extra puts or markers create unjournaled version IDs, and `down` will refuse cleanup rather than delete IDs absent from its journal.

## Hide, inspect, restore

An unqualified delete in a versioned bucket adds a delete marker. It hides current-key GETs while prior versions remain:

```sh
python3 lab.py hide
python3 lab.py check-hidden
python3 lab.py versions
python3 lab.py restore
python3 lab.py read-current
```

`check-hidden` runs normal `GetObject` and expects S3 `404 NoSuchKey`, then prints baseline, updated, and current marker IDs from version listing. `restore` verifies journal IDs and sole current marker, then deletes that exact marker version. Prior updated JSON becomes current again.

Reference AWS CLI equivalents (use only `LAB_BUCKET` from this run and recorded `MARKER_ID`):

```sh
aws s3api delete-object --bucket LAB_BUCKET --key settings.json
aws s3api get-object --bucket LAB_BUCKET --key settings.json current.json
aws s3api list-object-versions --bucket LAB_BUCKET --prefix settings.json
aws s3api delete-object --bucket LAB_BUCKET --key settings.json --version-id MARKER_ID
aws s3api get-object --bucket LAB_BUCKET --key settings.json current.json
```

These are reference only too. Helper commands record exact version IDs needed for safe cleanup.

## Cleanup

```sh
python3 lab.py down
```

Cleanup checks STS account, bucket region, canonical owner ID, and ownership tag. It lists every version and marker, refuses unexpected keys or unjournaled IDs, deletes each exact recorded version, then deletes the empty bucket and verifies absence for up to 90 seconds. A private cleanup receipt is written before journal removal. Ambiguous writes remain pending and block cleanup until resolved; helper never guesses version IDs.
