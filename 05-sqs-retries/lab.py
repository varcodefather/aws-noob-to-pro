#!/usr/bin/env python3
"""Bounded SQS standard-queue retry and DLQ lab; AWS CLI is the only dependency."""

import argparse
import json
import os
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path


REGION = "ap-southeast-2"
ACCOUNT = os.environ.get("LAB_ACCOUNT_ID", "")
PROJECT = "aws-sqs-retries"
VISIBILITY_SECONDS = 120
MAX_RECEIVE_COUNT = 2
POLL_ATTEMPTS = 8
POLL_DELAY_SECONDS = 1
CLEANUP_POLL_ATTEMPTS = 30
CLEANUP_POLL_DELAY_SECONDS = 3
STATE_FILE = Path(__file__).with_name(".lab-state.json")
CLEANUP_RECEIPT = Path(__file__).with_name("cleanup-receipt.json")


class LabError(Exception):
    pass


def save_state(state):
    tmp = STATE_FILE.with_suffix(".json.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(json.dumps(state, indent=2) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, STATE_FILE)
    os.chmod(STATE_FILE, 0o600)


def save_cleanup_receipt(receipt):
    tmp = CLEANUP_RECEIPT.with_suffix(".json.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(json.dumps(receipt, indent=2) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, CLEANUP_RECEIPT)
    os.chmod(CLEANUP_RECEIPT, 0o600)


def load_state():
    if not STATE_FILE.exists():
        raise LabError("No local lab journal. Run `up` first.")
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LabError(f"Cannot read local journal: {exc}") from exc


def aws(*args, allow_missing=False):
    profile = os.environ.get("AWS_PROFILE")
    if not profile:
        raise LabError("Set AWS_PROFILE to intended profile before running lab.")
    command = ["aws", *args, "--region", REGION, "--output", "json", "--no-cli-pager",
               "--cli-connect-timeout", "10", "--cli-read-timeout", "45"]
    try:
        result = subprocess.run(command, text=True, capture_output=True, check=False, timeout=60)
    except subprocess.TimeoutExpired as exc:
        raise LabError(f"AWS CLI timed out after 60 seconds: {exc.cmd[1]}") from exc
    if result.returncode:
        message = (result.stderr or result.stdout).strip()
        if allow_missing and ("QueueDoesNotExist" in message or
                              "AWS.SimpleQueueService.NonExistentQueue" in message):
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
        raise LabError("Set LAB_ACCOUNT_ID to your intended 12-digit AWS account ID.")
    identity = aws("sts", "get-caller-identity")
    if identity.get("Account") != ACCOUNT:
        raise LabError(f"Profile account must be {ACCOUNT}; got {identity.get('Account')!r}.")


def queue_names(state):
    return {
        "main": f"sqs-retries-{state['run_id']}-main",
        "dlq": f"sqs-retries-{state['run_id']}-dlq",
    }


def queue_spec(state, kind):
    return state["queues"].get(kind)


def resolve_url(state, kind):
    spec = queue_spec(state, kind)
    if spec is None:
        raise LabError(f"Journal has no {kind} queue entry.")
    if spec.get("url"):
        return spec["url"]
    name = spec["name"]
    result = aws("sqs", "get-queue-url", "--queue-name", name)
    url = result.get("QueueUrl")
    if not url:
        raise LabError(f"Could not resolve {name}; journal retained.")
    spec["url"] = url
    save_state(state)
    verify_owned(state, kind)
    return url


def verify_owned(state, kind):
    spec = queue_spec(state, kind)
    if not spec or not spec.get("url"):
        raise LabError(f"Missing journaled URL for {kind}; refusing mutation.")
    attrs = aws("sqs", "get-queue-attributes", "--queue-url", spec["url"],
                "--attribute-names", "QueueArn")
    arn = attrs.get("Attributes", {}).get("QueueArn", "")
    expected_prefix = f"arn:aws:sqs:{REGION}:{ACCOUNT}:{spec['name']}"
    if arn != expected_prefix:
        raise LabError(f"Queue ARN mismatch for {kind}; refusing mutation.")
    tags = aws("sqs", "list-queue-tags", "--queue-url", spec["url"]).get("Tags", {})
    if tags.get("Project") != PROJECT or tags.get("RunId") != state["run_id"]:
        raise LabError(f"Ownership tags mismatch for {kind}; refusing mutation.")


def create_queue(state, kind, attributes=None):
    spec = state["queues"][kind]
    params = {"QueueName": spec["name"], "tags": {"Project": PROJECT, "RunId": state["run_id"]}}
    if attributes:
        params["Attributes"] = attributes
    result = aws("sqs", "create-queue", "--cli-input-json", json.dumps(params))
    url = result.get("QueueUrl")
    if not url:
        raise LabError(f"Create response lacked QueueUrl for {spec['name']}; journal retained for safe recovery.")
    spec["url"] = url
    save_state(state)
    verify_owned(state, kind)


def cmd_up(_args):
    if STATE_FILE.exists():
        raise LabError("Journal already exists; use status or down before starting another run.")
    check_account()
    run_id = uuid.uuid4().hex
    state = {"run_id": run_id, "region": REGION, "account": ACCOUNT,
             "queues": {kind: {"name": name, "url": None, "receipt_handle": None}
                        for kind, name in queue_names({"run_id": run_id}).items()}}
    save_state(state)  # Intentional names let a later run inspect an ambiguous create safely.
    create_queue(state, "dlq", {"MessageRetentionPeriod": "86400", "SqsManagedSseEnabled": "true"})
    dlq_arn = aws("sqs", "get-queue-attributes", "--queue-url", state["queues"]["dlq"]["url"],
                  "--attribute-names", "QueueArn").get("Attributes", {}).get("QueueArn")
    if not dlq_arn:
        raise LabError("DLQ ARN missing; journal retained.")
    redrive = json.dumps({"deadLetterTargetArn": dlq_arn, "maxReceiveCount": str(MAX_RECEIVE_COUNT)})
    create_queue(state, "main", {"VisibilityTimeout": str(VISIBILITY_SECONDS),
                                  "MessageRetentionPeriod": "3600",
                                  "ReceiveMessageWaitTimeSeconds": "0",
                                  "SqsManagedSseEnabled": "true",
                                  "RedrivePolicy": redrive})
    print(f"Created run {run_id}; main and DLQ queues owned by this journal.")


def poll_attributes(url, allow_missing=False):
    for attempt in range(POLL_ATTEMPTS):
        try:
            result = aws("sqs", "get-queue-attributes", "--queue-url", url,
                         "--attribute-names", "ApproximateNumberOfMessages",
                         "ApproximateNumberOfMessagesNotVisible", "ApproximateNumberOfMessagesDelayed",
                         "VisibilityTimeout", "RedrivePolicy", "SqsManagedSseEnabled",
                         "QueueArn", allow_missing=allow_missing)
        except LabError:
            if attempt + 1 == POLL_ATTEMPTS:
                raise
            time.sleep(POLL_DELAY_SECONDS)
            continue
        if result is None:
            return None
        return result.get("Attributes", {})
    return {}


def cmd_status(_args):
    state = load_state()
    check_account()
    print(f"Region: {REGION} | counts below are approximate")
    for kind in ("main", "dlq"):
        spec = state["queues"][kind]
        if not spec.get("url"):
            print(f"{kind}: unresolved create; journal kept for safe recovery")
            continue
        verify_owned(state, kind)
        attrs = poll_attributes(spec["url"])
        print(f"{kind}: visible={attrs.get('ApproximateNumberOfMessages', '?')} "
              f"in_flight={attrs.get('ApproximateNumberOfMessagesNotVisible', '?')} "
              f"delayed={attrs.get('ApproximateNumberOfMessagesDelayed', '?')} "
              f"visibility={attrs.get('VisibilityTimeout', '?')} "
              f"sse_sqs={attrs.get('SqsManagedSseEnabled', '?')} "
              f"redrive={attrs.get('RedrivePolicy', 'none')}")


def queue_kind(args):
    return "dlq" if args.dlq else "main"


def cmd_send(args):
    state = load_state()
    check_account()
    kind = queue_kind(args)
    url = resolve_url(state, kind)
    verify_owned(state, kind)
    body = '{"order":"demo-1043","schemaVersion":999}' if args.poison else '{"order":"demo-1042","schemaVersion":1}'
    result = aws("sqs", "send-message", "--queue-url", url, "--message-body", body)
    print(f"Sent {'poison' if args.poison else 'positive'} message; MessageId={result.get('MessageId', 'unknown')}")


def cmd_receive(args):
    state = load_state()
    check_account()
    kind = queue_kind(args)
    url = resolve_url(state, kind)
    verify_owned(state, kind)
    system_attributes = ["ApproximateReceiveCount"]
    if kind == "dlq":
        system_attributes.append("DeadLetterQueueSourceArn")
    result = aws("sqs", "receive-message", "--queue-url", url, "--max-number-of-messages", "1",
                 "--wait-time-seconds", "2", "--message-system-attribute-names",
                 *system_attributes)
    messages = result.get("Messages", [])
    if not messages:
        print(f"Empty receive from {kind} after two-second long poll. This is not proof queue has no messages globally.")
        return
    msg = messages[0]
    count = msg.get("Attributes", {}).get("ApproximateReceiveCount", "unknown")
    queue_state = state["queues"][kind]
    previous_id = queue_state.get("last_message_id")
    previous_handle = queue_state.get("last_receipt_handle")
    message_id = msg.get("MessageId")
    receipt_handle = msg.get("ReceiptHandle")
    queue_state["last_message_id"] = message_id
    queue_state["last_receipt_handle"] = receipt_handle
    queue_state["receipt_handle"] = receipt_handle
    save_state(state)
    source_arn = msg.get("Attributes", {}).get("DeadLetterQueueSourceArn")
    source = f" DeadLetterQueueSourceArn={source_arn}" if source_arn else ""
    print(f"MessageId={message_id} ApproximateReceiveCount={count}{source}\nBody={msg.get('Body', '')}")
    if previous_id is not None:
        print(f"SameMessageId={message_id == previous_id} ReceiptHandleChanged={receipt_handle != previous_handle}")
    print(f"Saved latest receipt handle for {kind}; use expire or delete before another receive.")


def cmd_expire(args):
    state = load_state()
    check_account()
    kind = queue_kind(args)
    url = resolve_url(state, kind)
    verify_owned(state, kind)
    handle = state["queues"][kind].get("receipt_handle")
    if not handle:
        raise LabError(f"No saved receipt handle for {kind}; receive first.")
    aws("sqs", "change-message-visibility", "--queue-url", url, "--receipt-handle", handle,
        "--visibility-timeout", "0")
    state["queues"][kind]["receipt_handle"] = None
    save_state(state)
    print(f"Made current {kind} delivery visible immediately for deterministic retry demo.")


def cmd_delete(args):
    state = load_state()
    check_account()
    kind = queue_kind(args)
    url = resolve_url(state, kind)
    verify_owned(state, kind)
    handle = state["queues"][kind].get("receipt_handle")
    if not handle:
        raise LabError(f"No saved receipt handle for {kind}; receive first.")
    aws("sqs", "delete-message", "--queue-url", url, "--receipt-handle", handle)
    state["queues"][kind]["receipt_handle"] = None
    save_state(state)
    print(f"Deleted message using latest {kind} receipt handle.")


def cmd_down(_args):
    state = load_state()
    check_account()
    absent = set()
    for kind in ("main", "dlq"):
        spec = state["queues"][kind]
        if not spec.get("url"):
            # Recover only exact generated queue name; validate tags before adopting URL.
            result = aws("sqs", "get-queue-url", "--queue-name", spec["name"], allow_missing=True)
            if result is None:
                absent.add(kind)
                print(f"{kind}: queue confirmed absent")
                continue
            spec["url"] = result.get("QueueUrl")
            if not spec["url"]:
                raise LabError(f"Could not resolve {kind}; journal retained.")
            save_state(state)
        if poll_attributes(spec["url"], allow_missing=True) is None:
            absent.add(kind)
            print(f"{kind}: queue already absent")
            continue
        verify_owned(state, kind)
        aws("sqs", "delete-queue", "--queue-url", spec["url"])
        gone = False
        for attempt in range(CLEANUP_POLL_ATTEMPTS):
            if poll_attributes(spec["url"], allow_missing=True) is None:
                gone = True
                break
            if attempt + 1 < CLEANUP_POLL_ATTEMPTS:
                time.sleep(CLEANUP_POLL_DELAY_SECONDS)
        if not gone:
            raise LabError(f"{kind} deletion not confirmed; journal retained.")
        absent.add(kind)
        print(f"Deleted owned {kind} queue.")
    if absent != {"main", "dlq"}:
        raise LabError("Not all journaled queues confirmed absent; journal retained.")
    save_cleanup_receipt({"run_id": state["run_id"], "account": ACCOUNT, "region": REGION,
                          "deleted_queues": [state["queues"][kind]["name"] for kind in ("main", "dlq")],
                          "confirmed_absent": True, "completed_at_epoch": int(time.time())})
    STATE_FILE.unlink(missing_ok=True)
    print("Removed local journal.")


def make_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, fn in (("up", cmd_up), ("status", cmd_status), ("down", cmd_down)):
        sub.add_parser(name).set_defaults(func=fn)
    for name, fn in (("send", cmd_send), ("receive", cmd_receive), ("expire", cmd_expire), ("delete", cmd_delete)):
        item = sub.add_parser(name)
        item.add_argument("--dlq", action="store_true", help="target dead-letter queue")
        if name == "send":
            item.add_argument("--poison", action="store_true", help="send valid JSON with unsupported schema version")
        item.set_defaults(func=fn)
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
