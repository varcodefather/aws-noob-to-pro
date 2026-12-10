#!/usr/bin/env python3
"""Small S3 versioning recovery lab using Python standard library and AWS CLI."""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path


REGION = "ap-southeast-2"
ACCOUNT = os.environ.get("LAB_ACCOUNT_ID", "")
PROJECT = "aws-s3-versioning"
BUCKET_PREFIX = "vcf-s3-recovery-"
OBJECT_KEY = "settings.json"
PROPAGATION_SECONDS = 15 * 60
POLL_ATTEMPTS = 30
POLL_DELAY_SECONDS = 3
ORIGINAL_BODY = '{"environment":"training","recovery":"baseline"}\n'
OVERWRITE_BODY = '{"environment":"training","recovery":"updated"}\n'
STATE_FILE = Path(__file__).with_name(".lab-state.json")
CLEANUP_RECEIPT = Path(__file__).with_name("cleanup-receipt.json")
PUBLIC_BLOCK = {"BlockPublicAcls": True, "IgnorePublicAcls": True,
                "BlockPublicPolicy": True, "RestrictPublicBuckets": True}


class LabError(Exception):
    pass


def save_private(path, data):
    temp = path.with_suffix(path.suffix + ".tmp")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(json.dumps(data, indent=2) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)
    os.chmod(path, 0o600)


def save_state(state):
    save_private(STATE_FILE, state)


def load_state():
    if not STATE_FILE.exists():
        raise LabError("No local journal. Run `up` first.")
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LabError(f"Cannot read journal: {exc}") from exc
    if state.get("account") != ACCOUNT or state.get("region") != REGION:
        raise LabError("Journal account or region differs from current settings; refusing AWS operation.")
    return state


def aws(*args, missing=None):
    if not os.environ.get("AWS_PROFILE"):
        raise LabError("Set AWS_PROFILE to intended profile before running lab.")
    command = ["aws", *args, "--region", REGION, "--output", "json", "--no-cli-pager",
               "--cli-connect-timeout", "10", "--cli-read-timeout", "45"]
    try:
        result = subprocess.run(command, text=True, capture_output=True, check=False, timeout=60)
    except subprocess.TimeoutExpired as exc:
        raise LabError(f"AWS CLI timed out after 60 seconds during {exc.cmd[1]}.") from exc
    if result.returncode:
        message = (result.stderr or result.stdout).strip()
        if missing == "bucket" and any(code in message for code in
                                        ("NoSuchBucket", "NotFound", "(404)")):
            return None
        if missing == "object" and any(code in message for code in
                                        ("NoSuchKey", "NotFound", "(404)")):
            return None
        raise LabError(f"AWS CLI failed ({result.returncode}): {message}")
    if not result.stdout.strip():
        return {}
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise LabError(f"AWS CLI returned invalid JSON: {exc}") from exc


def check_account():
    if not re.fullmatch(r"[0-9]{12}", ACCOUNT):
        raise LabError("Set LAB_ACCOUNT_ID to intended 12-digit AWS account ID.")
    identity = aws("sts", "get-caller-identity")
    if identity.get("Account") != ACCOUNT:
        raise LabError("Selected AWS profile does not match LAB_ACCOUNT_ID; refusing operation.")


def bucket_tags(bucket):
    tags = aws("s3api", "get-bucket-tagging", "--bucket", bucket).get("TagSet", [])
    return {item.get("Key"): item.get("Value") for item in tags}


def head_bucket(bucket, allow_missing=False):
    return aws("s3api", "head-bucket", "--bucket", bucket,
               missing="bucket" if allow_missing else None)


def verify_bucket(state):
    bucket = state["bucket"]
    run_id = state.get("run_id", "")
    if (not isinstance(run_id, str) or not re.fullmatch(r"[0-9a-f]{32}", run_id)
            or bucket != BUCKET_PREFIX + state["run_id"] or not state.get("created")):
        raise LabError("Bucket does not match journaled purpose or create marker; refusing mutation.")
    head_bucket(bucket)
    location = aws("s3api", "get-bucket-location", "--bucket", bucket).get("LocationConstraint")
    if location != REGION:
        raise LabError("Bucket region differs from lab region; refusing mutation.")
    tags = bucket_tags(bucket)
    if tags.get("Project") != PROJECT or tags.get("RunId") != state["run_id"]:
        raise LabError("Bucket ownership tags mismatch; refusing mutation.")
    acl = aws("s3api", "get-bucket-acl", "--bucket", bucket)
    owner_id = acl.get("Owner", {}).get("ID")
    if not owner_id or owner_id != state.get("owner_id"):
        raise LabError("Bucket owner ID mismatch; refusing mutation.")
    return bucket


def verify_public_block(state):
    result = aws("s3api", "get-public-access-block", "--bucket", state["bucket"])
    config = result.get("PublicAccessBlockConfiguration", {})
    if config != PUBLIC_BLOCK:
        raise LabError("All four bucket public-access blocks must remain enabled.")
    return config


def check_versioning(state, reconcile=False):
    result = aws("s3api", "get-bucket-versioning", "--bucket", state["bucket"])
    if result.get("Status") != "Enabled":
        raise LabError("Bucket versioning is not Enabled.")
    if reconcile and (not state.get("versioning_enabled_epoch") or
                      state.get("operations", {}).get("versioning_enable") == "pending"):
        # Starting the safety clock now is conservative after an ambiguous enable response.
        state["versioning_enabled_epoch"] = int(time.time())
        state["operations"]["versioning_enable"] = "complete"
        save_state(state)
    return result


def create_bucket(state):
    if state["bucket"] != BUCKET_PREFIX + state["run_id"]:
        raise LabError("Generated bucket name is outside lab prefix.")
    payload = {"Bucket": state["bucket"],
               "CreateBucketConfiguration": {"LocationConstraint": REGION}}
    aws("s3api", "create-bucket", "--cli-input-json", json.dumps(payload))
    state["created"] = True
    save_state(state)  # Persist create success before any following operation.
    acl = aws("s3api", "get-bucket-acl", "--bucket", state["bucket"])
    owner_id = acl.get("Owner", {}).get("ID")
    if not owner_id:
        raise LabError("Created bucket has no readable owner ID; journal retained.")
    state["owner_id"] = owner_id
    save_state(state)
    # This first tag write is authorized by successful create response and exact journal name.
    aws("s3api", "put-bucket-tagging", "--bucket", state["bucket"],
        "--tagging", json.dumps({"TagSet": [{"Key": "Project", "Value": PROJECT},
                                             {"Key": "RunId", "Value": state["run_id"]}]}))
    verify_bucket(state)


def cmd_up(_args):
    if STATE_FILE.exists():
        raise LabError("Journal exists; use status or down before starting another run.")
    check_account()
    run_id = uuid.uuid4().hex
    state = {"run_id": run_id, "account": ACCOUNT, "region": REGION,
             "bucket": BUCKET_PREFIX + run_id, "created": False, "owner_id": None,
             "versioning_enable_started_epoch": None, "versioning_enabled_epoch": None,
             "original_version_id": None, "overwrite_version_id": None,
             "delete_marker_version_id": None, "delete_marker_state": "none",
             "operations": {}}
    save_state(state)  # Journal exact intended bucket name before create.
    create_bucket(state)
    verify_bucket(state)
    aws("s3api", "put-public-access-block", "--bucket", state["bucket"],
        "--public-access-block-configuration", json.dumps(PUBLIC_BLOCK))
    verify_public_block(state)
    verify_bucket(state)
    state["versioning_enable_started_epoch"] = int(time.time())
    state["operations"]["versioning_enable"] = "pending"
    save_state(state)
    aws("s3api", "put-bucket-versioning", "--bucket", state["bucket"],
        "--versioning-configuration", json.dumps({"Status": "Enabled"}))
    check_versioning(state)
    state["versioning_enabled_epoch"] = int(time.time())
    state["operations"]["versioning_enable"] = "complete"
    save_state(state)
    print(f"Created private versioned bucket {state['bucket']} in {REGION}.")
    print("Versioning propagation wait: at least 15 minutes before first object upload.")


def version_wait_remaining(state):
    enabled = state.get("versioning_enabled_epoch")
    if not enabled:
        return PROPAGATION_SECONDS
    return max(0, PROPAGATION_SECONDS - (int(time.time()) - int(enabled)))


def cmd_status(_args):
    state = load_state()
    check_account()
    verify_bucket(state)
    versioning = check_versioning(state, reconcile=True)
    blocks = verify_public_block(state)
    remaining = version_wait_remaining(state)
    label = "ready for original upload" if remaining == 0 else f"wait {remaining}s before first upload"
    print(f"Bucket: {state['bucket']} | region: {REGION}")
    print(f"Versioning: {versioning['Status']} | {label}")
    print("Public access blocks: " + ", ".join(key for key, value in blocks.items() if value))
    print(f"Objects: original={'yes' if state.get('original_version_id') else 'no'} "
          f"overwrite={'yes' if state.get('overwrite_version_id') else 'no'} "
          f"marker={state.get('delete_marker_state', 'none')}")
    pending = [name for name, status in state.get("operations", {}).items() if status == "pending"]
    if pending:
        print("Pending operation recovery required: " + ", ".join(pending))


def list_all_versions(state):
    result = aws("s3api", "list-object-versions", "--bucket", state["bucket"])
    return result.get("Versions", []), result.get("DeleteMarkers", [])


def object_rows(state):
    versions, markers = list_all_versions(state)
    return ([row for row in versions if row.get("Key") == OBJECT_KEY],
            [row for row in markers if row.get("Key") == OBJECT_KEY])


def require_no_pending(state):
    pending = [name for name, status in state.get("operations", {}).items()
               if status == "pending"]
    if pending:
        raise LabError("Resolve pending operation before continuing: " + ", ".join(pending))


def require_ready_for_put(state):
    verify_bucket(state)
    verify_public_block(state)
    check_versioning(state)
    if not state.get("versioning_enabled_epoch"):
        raise LabError("Versioning enable time unresolved; inspect status before uploads.")
    remaining = version_wait_remaining(state)
    if remaining:
        raise LabError(f"Wait {remaining} more seconds after enabling versioning before first upload.")
    require_no_pending(state)


def put_fixed_version(state, operation, body):
    state["operations"][operation] = "pending"
    state[operation + "_started_epoch"] = int(time.time())
    save_state(state)
    with tempfile.TemporaryDirectory(prefix="s3-versioning-") as directory:
        body_path = Path(directory) / "settings.txt"
        body_path.write_text(body, encoding="utf-8")
        os.chmod(body_path, 0o600)
        result = aws("s3api", "put-object", "--bucket", state["bucket"],
                     "--key", OBJECT_KEY, "--body", str(body_path),
                     "--content-type", "application/json")
    version_id = result.get("VersionId")
    if not version_id or version_id == "null":
        raise LabError("PutObject did not return a version ID; journal retained for safe recovery.")
    state[operation + "_version_id"] = version_id
    state["operations"][operation] = "complete"
    save_state(state)
    return version_id


def cmd_original(_args):
    state = load_state()
    check_account()
    require_ready_for_put(state)
    if state.get("original_version_id"):
        raise LabError("Original version already exists; refusing duplicate upload.")
    if state.get("overwrite_version_id") or state.get("delete_marker_version_id"):
        raise LabError("Original upload must be first object operation.")
    version_id = put_fixed_version(state, "original", ORIGINAL_BODY)
    print(f"Uploaded baseline settings.json | VersionId={version_id}")


def cmd_overwrite(_args):
    state = load_state()
    check_account()
    require_ready_for_put(state)
    if not state.get("original_version_id"):
        raise LabError("Run original first.")
    if state.get("overwrite_version_id"):
        raise LabError("Overwrite already exists; refusing duplicate upload.")
    if state.get("delete_marker_version_id"):
        raise LabError("Cannot overwrite after delete-marker workflow began.")
    version_id = put_fixed_version(state, "overwrite", OVERWRITE_BODY)
    print(f"Uploaded updated settings.json | VersionId={version_id}")


def cmd_versions(_args):
    state = load_state()
    check_account()
    verify_bucket(state)
    require_no_pending(state)
    versions, markers = object_rows(state)
    print(f"Key: {OBJECT_KEY}")
    for row in versions:
        label = "baseline" if row.get("VersionId") == state.get("original_version_id") else "updated"
        print(f"{label}: {row.get('VersionId')} latest={row.get('IsLatest')}")
    for row in markers:
        print(f"marker: {row.get('VersionId')} latest={row.get('IsLatest')}")
    if not versions and not markers:
        print("No versions or delete markers.")


def cmd_hide(_args):
    state = load_state()
    check_account()
    verify_bucket(state)
    check_versioning(state)
    require_no_pending(state)
    if not state.get("overwrite_version_id"):
        raise LabError("Run overwrite before hide.")
    if state.get("delete_marker_version_id"):
        raise LabError("Delete-marker operation already started; inspect versions and status.")
    state["operations"]["hide"] = "pending"
    state["hide_started_epoch"] = int(time.time())
    save_state(state)
    result = aws("s3api", "delete-object", "--bucket", state["bucket"], "--key", OBJECT_KEY)
    marker_id = result.get("VersionId")
    if result.get("DeleteMarker") is not True or not marker_id or marker_id == "null":
        raise LabError("DeleteObject did not return expected versioned delete marker; journal retained.")
    state["delete_marker_version_id"] = marker_id
    state["delete_marker_state"] = "active"
    state["operations"]["hide"] = "complete"
    save_state(state)
    print(f"Created current delete marker | VersionId={marker_id}")


def require_current_marker(state):
    marker_id = state.get("delete_marker_version_id")
    if not marker_id or state.get("delete_marker_state") != "active":
        raise LabError("No journaled active delete marker; run hide first.")
    versions, markers = object_rows(state)
    expected_versions = {state.get("original_version_id"), state.get("overwrite_version_id")} - {None}
    if {row.get("VersionId") for row in versions} != expected_versions:
        raise LabError("Object versions differ from journal; refusing operation.")
    if len(markers) != 1 or markers[0].get("VersionId") != marker_id:
        raise LabError("Unexpected delete markers found; refusing operation.")
    current_markers = [row for row in markers if row.get("IsLatest") is True]
    if len(current_markers) != 1 or current_markers[0].get("VersionId") != marker_id:
        raise LabError("Current delete marker differs from journal; refusing operation.")
    if any(row.get("IsLatest") is True for row in versions):
        raise LabError("Object version is current alongside marker; refusing operation.")
    return marker_id, versions, markers


def cmd_check_hidden(_args):
    state = load_state()
    check_account()
    verify_bucket(state)
    require_no_pending(state)
    marker_id, versions, _markers = require_current_marker(state)
    with tempfile.TemporaryDirectory(prefix="s3-versioning-") as directory:
        destination = Path(directory) / "current.json"
        result = aws("s3api", "get-object", "--bucket", state["bucket"], "--key", OBJECT_KEY,
                     str(destination), missing="object")
    if result is not None:
        raise LabError("Current GetObject succeeded; delete marker is not hiding the key.")
    print("GetObject: 404 NoSuchKey")
    print(f"Marker: {marker_id} (current)")
    for version in versions:
        label = "baseline" if version.get("VersionId") == state["original_version_id"] else "updated"
        print(f"{label}: {version.get('VersionId')} latest={version.get('IsLatest')}")


def cmd_restore(_args):
    state = load_state()
    check_account()
    verify_bucket(state)
    if state.get("operations", {}).get("restore") == "pending":
        _versions, markers = object_rows(state)
        marker_id = state.get("delete_marker_version_id")
        if marker_id and not any(row.get("VersionId") == marker_id for row in markers):
            actual_id, body = read_version(state)
            if actual_id != state.get("overwrite_version_id") or body != OVERWRITE_BODY:
                raise LabError("Restore response was ambiguous; current object did not verify.")
            state["delete_marker_state"] = "restored"
            state["operations"]["restore"] = "complete"
            save_state(state)
            print("Previous restore verified; updated version is current.")
            return
    require_no_pending(state)
    marker_id, versions, _markers = require_current_marker(state)
    expected_versions = {state.get("original_version_id"), state.get("overwrite_version_id")} - {None}
    if {row.get("VersionId") for row in versions} != expected_versions:
        raise LabError("Object versions differ from journal; refusing restore.")
    state["operations"]["restore"] = "pending"
    save_state(state)
    aws("s3api", "delete-object", "--bucket", state["bucket"], "--key", OBJECT_KEY,
        "--version-id", marker_id)
    actual_id, body = read_version(state)
    if actual_id != state.get("overwrite_version_id") or body != OVERWRITE_BODY:
        raise LabError("Marker removed, but current version did not restore expected updated JSON.")
    state["delete_marker_state"] = "restored"
    state["operations"]["restore"] = "complete"
    save_state(state)
    print(f"Removed only expected current delete marker VersionId={marker_id}; prior version is current.")


def read_version(state, version_id=None):
    verify_bucket(state)
    with tempfile.TemporaryDirectory(prefix="s3-versioning-") as directory:
        destination = Path(directory) / "download.txt"
        args = ["s3api", "get-object", "--bucket", state["bucket"], "--key", OBJECT_KEY]
        if version_id:
            args.extend(("--version-id", version_id))
        args.append(str(destination))
        result = aws(*args)
        body = destination.read_text(encoding="utf-8")
    if not result.get("VersionId") or result.get("VersionId") == "null":
        raise LabError("GetObject returned no version ID; refusing to report versioned read.")
    return result["VersionId"], body


def cmd_read_current(_args):
    state = load_state()
    check_account()
    require_no_pending(state)
    if state.get("delete_marker_state") == "active":
        raise LabError("Current key is hidden; run restore before read-current.")
    expected = state.get("overwrite_version_id") or state.get("original_version_id")
    if not expected:
        raise LabError("No uploaded version to read.")
    version_id, body = read_version(state)
    if version_id != expected:
        raise LabError("Current version ID differs from journal; refusing to show contents.")
    expected_body = OVERWRITE_BODY if state.get("overwrite_version_id") else ORIGINAL_BODY
    if body != expected_body:
        raise LabError("Current object contents differ from fixed lab payload.")
    print(f"Current VersionId={version_id}\n{body}")


def cmd_read_original(_args):
    state = load_state()
    check_account()
    version_id = state.get("original_version_id")
    if not version_id:
        raise LabError("No original version to read; run original first.")
    actual_id, body = read_version(state, version_id)
    if actual_id != version_id or body != ORIGINAL_BODY:
        raise LabError("Original version contents differ from fixed lab payload.")
    print(f"Original VersionId={actual_id}\n{body}")


def recorded_version_ids(state):
    return {value for key, value in state.items()
            if key in {"original_version_id", "overwrite_version_id", "delete_marker_version_id"}
            and value and value != "null"}


def cmd_down(_args):
    state = load_state()
    check_account()
    if head_bucket(state["bucket"], allow_missing=True) is None:
        save_private(CLEANUP_RECEIPT, {"run_id": state["run_id"], "bucket": state["bucket"],
                                       "region": REGION,
                                       "original_version_id": state.get("original_version_id"),
                                       "overwrite_version_id": state.get("overwrite_version_id"),
                                       "delete_marker_version_id": state.get("delete_marker_version_id"),
                                       "delete_marker_restored": state.get("delete_marker_state") == "restored",
                                       "confirmed_absent": True, "completed_at_epoch": int(time.time())})
        STATE_FILE.unlink(missing_ok=True)
        print("Journaled bucket already absent; removed local journal.")
        return
    verify_bucket(state)
    require_no_pending(state)
    versions, markers = list_all_versions(state)
    all_rows = versions + markers
    unexpected_keys = sorted({row.get("Key") for row in all_rows if row.get("Key") != OBJECT_KEY})
    if unexpected_keys:
        raise LabError("Unexpected object keys found; refusing cleanup: " + ", ".join(unexpected_keys))
    expected_ids = recorded_version_ids(state)
    unknown_ids = sorted({row.get("VersionId") for row in all_rows
                          if row.get("VersionId") not in expected_ids})
    if unknown_ids:
        raise LabError("Unjournaled versions or markers found; refusing cleanup.")
    for row in all_rows:
        version_id = row.get("VersionId")
        if not version_id or version_id == "null":
            raise LabError("Unversioned object found; refusing cleanup.")
        verify_bucket(state)
        aws("s3api", "delete-object", "--bucket", state["bucket"], "--key", OBJECT_KEY,
            "--version-id", version_id)
    remaining_versions, remaining_markers = list_all_versions(state)
    if remaining_versions or remaining_markers:
        raise LabError("Object versions remain after exact deletes; journal retained.")
    verify_bucket(state)
    aws("s3api", "delete-bucket", "--bucket", state["bucket"])
    gone = False
    for attempt in range(POLL_ATTEMPTS):
        if head_bucket(state["bucket"], allow_missing=True) is None:
            gone = True
            break
        if attempt + 1 < POLL_ATTEMPTS:
            time.sleep(POLL_DELAY_SECONDS)
    if not gone:
        raise LabError("Bucket deletion not confirmed within 90 seconds; journal retained.")
    save_private(CLEANUP_RECEIPT, {"run_id": state["run_id"], "bucket": state["bucket"],
                                   "region": REGION,
                                   "original_version_id": state.get("original_version_id"),
                                   "overwrite_version_id": state.get("overwrite_version_id"),
                                   "delete_marker_version_id": state.get("delete_marker_version_id"),
                                   "delete_marker_restored": state.get("delete_marker_state") == "restored",
                                   "deleted_versions": len(all_rows), "confirmed_absent": True,
                                   "completed_at_epoch": int(time.time())})
    STATE_FILE.unlink(missing_ok=True)
    print("Deleted owned bucket and all journaled versions; bucket absence confirmed.")


def make_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command, function in (("up", cmd_up), ("status", cmd_status), ("down", cmd_down)):
        sub.add_parser(command).set_defaults(func=function)
    for command, function in (("original", cmd_original), ("overwrite", cmd_overwrite),
                              ("versions", cmd_versions), ("hide", cmd_hide),
                              ("check-hidden", cmd_check_hidden), ("restore", cmd_restore),
                              ("read-current", cmd_read_current),
                              ("read-original", cmd_read_original)):
        sub.add_parser(command).set_defaults(func=function)
    return parser


def main():
    try:
        args = make_parser().parse_args()
        args.func(args)
    except LabError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
