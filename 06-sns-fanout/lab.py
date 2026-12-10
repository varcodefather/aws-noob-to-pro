#!/usr/bin/env python3
"""Bounded SNS standard-topic fanout lab; AWS CLI is the only dependency."""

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
PROJECT = "aws-sns-fanout"
MAX_PUBLISHES = 20
CLEANUP_ATTEMPTS = 30
CLEANUP_DELAY_SECONDS = 3
SUBSCRIPTION_PROPAGATION_ATTEMPTS = 5
SUBSCRIPTION_PROPAGATION_DELAY_SECONDS = 1
STATE_FILE = Path(__file__).with_name(".lab-state.json")
CLEANUP_RECEIPT = Path(__file__).with_name("cleanup-receipt.json")
OWNER_CACHE = set()


class LabError(Exception):
    pass


def save_json_private(path, value):
    tmp = path.with_suffix(path.suffix + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)
    os.chmod(path, 0o600)


def save_state(state):
    save_json_private(STATE_FILE, state)


def load_state():
    if not STATE_FILE.exists():
        raise LabError("No local lab journal. Run `up` first.")
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LabError(f"Cannot read local journal: {exc}") from exc
    if state.get("account") != ACCOUNT or state.get("region") != REGION:
        raise LabError("Journal account or region differs from current LAB_ACCOUNT_ID; refusing AWS operation.")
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
        if missing == "queue" and ("QueueDoesNotExist" in message or
                                    "AWS.SimpleQueueService.NonExistentQueue" in message):
            return None
        if missing in {"topic", "subscription"} and (
                "(NotFound)" in message or "(NotFoundException)" in message):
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


def names(run_id):
    short_id = run_id[:12]
    return {"topic": f"sns-fanout-{short_id}",
            "billing": f"sns-fanout-{short_id}-billing",
            "warehouse": f"sns-fanout-{short_id}-warehouse"}


def expected_topic_arn(state):
    return f"arn:aws:sns:{REGION}:{ACCOUNT}:{state['topic']['name']}"


def expected_queue_arn(state, kind):
    return f"arn:aws:sqs:{REGION}:{ACCOUNT}:{state['queues'][kind]['name']}"


def topic_tags(arn):
    rows = aws("sns", "list-tags-for-resource", "--resource-arn", arn).get("Tags", [])
    return {row.get("Key"): row.get("Value") for row in rows}


def verify_topic(state, arn=None):
    arn = arn or state["topic"].get("arn")
    if not arn or arn != expected_topic_arn(state):
        raise LabError("Topic ARN missing or differs from journal-generated name; refusing mutation.")
    cache_key = ("topic", state["run_id"], arn)
    if cache_key in OWNER_CACHE:
        return arn
    attrs = aws("sns", "get-topic-attributes", "--topic-arn", arn)
    if not attrs.get("Attributes"):
        raise LabError("Topic attributes missing; refusing mutation.")
    tags = topic_tags(arn)
    if tags.get("Project") != PROJECT or tags.get("RunId") != state["run_id"]:
        raise LabError("Topic ownership tags mismatch; refusing mutation.")
    OWNER_CACHE.add(cache_key)
    return arn


def queue_attributes(url, missing=None):
    result = aws("sqs", "get-queue-attributes", "--queue-url", url,
                 "--attribute-names", "QueueArn", "Policy", "MessageRetentionPeriod",
                 "SqsManagedSseEnabled", "ApproximateNumberOfMessages",
                 "ApproximateNumberOfMessagesNotVisible", "ApproximateNumberOfMessagesDelayed",
                 missing=missing)
    return None if result is None else result.get("Attributes", {})


def verify_queue(state, kind, url=None):
    spec = state["queues"][kind]
    url = url or spec.get("url")
    if not url:
        raise LabError(f"Missing journaled URL for {kind}; refusing mutation.")
    cache_key = ("queue", state["run_id"], url)
    attrs = queue_attributes(url)
    if cache_key in OWNER_CACHE:
        return url, attrs
    if attrs.get("QueueArn") != expected_queue_arn(state, kind):
        raise LabError(f"Queue ARN mismatch for {kind}; refusing mutation.")
    tags = aws("sqs", "list-queue-tags", "--queue-url", url).get("Tags", {})
    if tags.get("Project") != PROJECT or tags.get("RunId") != state["run_id"]:
        raise LabError(f"Queue ownership tags mismatch for {kind}; refusing mutation.")
    OWNER_CACHE.add(cache_key)
    return url, attrs


def resolve_queue(state, kind, allow_missing=False):
    spec = state["queues"][kind]
    if spec.get("url"):
        if allow_missing:
            attrs = queue_attributes(spec["url"], missing="queue")
            if attrs is None:
                return None
        verify_queue(state, kind)
        return spec["url"]
    result = aws("sqs", "get-queue-url", "--queue-name", spec["name"],
                 missing="queue" if allow_missing else None)
    if result is None:
        return None
    url = result.get("QueueUrl")
    if not url:
        raise LabError(f"Could not resolve exact generated queue {kind}; journal retained.")
    verify_queue(state, kind, url)  # Validate tags and ARN before adopting URL into journal.
    spec["url"] = url
    save_state(state)
    return url


def verify_subscription(state, kind, subscription_arn=None, queue_may_be_absent=False):
    spec = state["queues"][kind]
    arn = subscription_arn or spec.get("subscription_arn")
    if not arn or arn == "PendingConfirmation":
        raise LabError(f"Missing confirmed {kind} subscription ARN; refusing mutation.")
    verify_topic(state)
    attrs = aws("sns", "get-subscription-attributes", "--subscription-arn", arn,
                missing="subscription")
    if attrs is None:
        return None
    attrs = attrs.get("Attributes", {})
    if (attrs.get("SubscriptionArn") != arn or attrs.get("TopicArn") != state["topic"]["arn"]
            or attrs.get("Protocol") != "sqs"
            or attrs.get("Endpoint") != expected_queue_arn(state, kind)):
        raise LabError(f"Subscription does not match journaled {kind} endpoint; refusing mutation.")
    queue_url = resolve_queue(state, kind, allow_missing=queue_may_be_absent)
    if queue_url is None and not queue_may_be_absent:
        raise LabError(f"Could not verify {kind} queue ownership; refusing subscription mutation.")
    if queue_url is None:
        # Topic ownership plus exact generated endpoint identify this lab subscription.
        return attrs
    verify_queue(state, kind)
    return attrs


def make_queue_policy(state, kind):
    return {
        "Version": "2012-10-17",
        "Statement": [{
            "Sid": "AllowThisTopicOnly",
            "Effect": "Allow",
            "Principal": {"Service": "sns.amazonaws.com"},
            "Action": "sqs:SendMessage",
            "Resource": expected_queue_arn(state, kind),
            "Condition": {"ArnEquals": {"aws:SourceArn": state["topic"]["arn"]},
                          "StringEquals": {"aws:SourceAccount": ACCOUNT}},
        }],
    }


def create_topic(state):
    payload = {"Name": state["topic"]["name"],
               "Tags": [{"Key": "Project", "Value": PROJECT},
                        {"Key": "RunId", "Value": state["run_id"]}]}
    result = aws("sns", "create-topic", "--cli-input-json", json.dumps(payload))
    arn = result.get("TopicArn")
    if not arn:
        raise LabError("CreateTopic response lacked ARN; journal retained for exact-name recovery.")
    state["topic"]["arn"] = arn
    save_state(state)  # Save immediately after each successful create.
    verify_topic(state, arn)


def create_queue(state, kind):
    spec = state["queues"][kind]
    payload = {
        "QueueName": spec["name"],
        "Attributes": {"MessageRetentionPeriod": "3600", "SqsManagedSseEnabled": "true"},
        "tags": {"Project": PROJECT, "RunId": state["run_id"]},
    }
    result = aws("sqs", "create-queue", "--cli-input-json", json.dumps(payload))
    url = result.get("QueueUrl")
    if not url:
        raise LabError(f"CreateQueue response lacked URL for {kind}; journal retained for recovery.")
    spec["url"] = url
    save_state(state)
    verify_queue(state, kind)


def subscribe_queue(state, kind):
    spec = state["queues"][kind]
    verify_topic(state)
    verify_queue(state, kind)
    payload = {"TopicArn": state["topic"]["arn"], "Protocol": "sqs",
               "Endpoint": expected_queue_arn(state, kind),
               "Attributes": {"RawMessageDelivery": "true"}}
    result = aws("sns", "subscribe", "--cli-input-json", json.dumps(payload))
    arn = result.get("SubscriptionArn")
    if not arn or arn == "PendingConfirmation":
        raise LabError(f"Subscribe did not return a confirmed {kind} ARN; journal retained.")
    spec["subscription_arn"] = arn
    spec["raw_message_delivery"] = True
    save_state(state)
    verify_subscription(state, kind)


def cmd_up(_args):
    if STATE_FILE.exists():
        raise LabError("Journal already exists; use status or down before starting another run.")
    check_account()
    run_id = uuid.uuid4().hex
    generated = names(run_id)
    state = {
        "run_id": run_id,
        "account": ACCOUNT,
        "region": REGION,
        "topic": {"name": generated["topic"], "arn": None},
        "queues": {kind: {"name": generated[kind], "url": None,
                          "subscription_arn": None, "raw_message_delivery": True}
                   for kind in ("billing", "warehouse")},
        "publish_count": 0,
        "deliveries": [],
    }
    save_state(state)  # Persist exact generated names before any create call.
    create_topic(state)
    for kind in ("billing", "warehouse"):
        create_queue(state, kind)
    for kind in ("billing", "warehouse"):
        verify_topic(state)
        verify_queue(state, kind)
        policy = make_queue_policy(state, kind)
        aws("sqs", "set-queue-attributes", "--queue-url", state["queues"][kind]["url"],
            "--attributes", json.dumps({"Policy": json.dumps(policy, separators=(",", ":"))}))
        OWNER_CACHE.discard(("queue", state["run_id"], state["queues"][kind]["url"]))
        _, attrs = verify_queue(state, kind)
        if not policy_scoped(state, kind, parse_policy(attrs)):
            raise LabError(f"Installed {kind} queue policy did not match topic/account scope.")
    for kind in ("billing", "warehouse"):
        subscribe_queue(state, kind)
    print(f"Created tagged SNS topic and billing/warehouse queues for run {run_id[:12]}.")


def subscription_rows(state):
    verify_topic(state)
    result = aws("sns", "list-subscriptions-by-topic", "--topic-arn", state["topic"]["arn"])
    return result.get("Subscriptions", [])


def find_subscription(state, kind):
    matches = [item for item in subscription_rows(state)
               if item.get("Protocol") == "sqs"
               and item.get("Endpoint") == expected_queue_arn(state, kind)]
    if len(matches) > 1:
        raise LabError(f"More than one {kind} subscription found on owned topic; refusing mutation.")
    if not matches:
        return None
    arn = matches[0].get("SubscriptionArn")
    if not arn or arn == "PendingConfirmation":
        raise LabError(f"{kind} subscription is not confirmed; refusing mutation.")
    attrs = verify_subscription(state, kind, arn, queue_may_be_absent=True)
    if attrs is None:
        return None
    state["queues"][kind]["subscription_arn"] = arn
    state["queues"][kind]["raw_message_delivery"] = attrs.get("RawMessageDelivery") == "true"
    save_state(state)
    return arn, attrs


def parse_policy(attrs):
    try:
        return json.loads(attrs.get("Policy", "{}"))
    except json.JSONDecodeError as exc:
        raise LabError(f"Queue policy is not valid JSON: {exc}") from exc


def policy_scoped(state, kind, policy):
    for statement in policy.get("Statement", []):
        principal = statement.get("Principal", {})
        condition = statement.get("Condition", {})
        if (statement.get("Effect") == "Allow" and statement.get("Action") == "sqs:SendMessage"
                and statement.get("Resource") == expected_queue_arn(state, kind)
                and principal.get("Service") == "sns.amazonaws.com"
                and condition.get("ArnEquals", {}).get("aws:SourceArn") == state["topic"]["arn"]
                and condition.get("StringEquals", {}).get("aws:SourceAccount") == ACCOUNT):
            return True
    return False


def cmd_status(_args):
    state = load_state()
    check_account()
    verify_topic(state)
    print(f"Topic: {state['topic']['name']} | region: {REGION}")
    for kind in ("billing", "warehouse"):
        url = resolve_queue(state, kind)
        _, attrs = verify_queue(state, kind, url)
        found = find_subscription(state, kind)
        sub_attrs = found[1] if found else {}
        policy = parse_policy(attrs)
        print(f"{kind}: visible={attrs.get('ApproximateNumberOfMessages', '?')} "
              f"in_flight={attrs.get('ApproximateNumberOfMessagesNotVisible', '?')} "
              f"retention={attrs.get('MessageRetentionPeriod', '?')} "
              f"sse_sqs={attrs.get('SqsManagedSseEnabled', '?')} "
              f"policy_scoped={policy_scoped(state, kind, policy)} "
              f"raw_delivery={sub_attrs.get('RawMessageDelivery', 'missing')}")


def cmd_policy(_args):
    state = load_state()
    check_account()
    verify_topic(state)
    url = resolve_queue(state, "billing")
    _, attrs = verify_queue(state, "billing", url)
    policy = parse_policy(attrs)
    if not policy_scoped(state, "billing", policy):
        raise LabError("Billing queue policy does not scope SNS SendMessage to this topic and account.")
    print(json.dumps(policy, indent=2))


def cmd_publish(args):
    state = load_state()
    check_account()
    if state.get("publish_count", 0) >= MAX_PUBLISHES:
        raise LabError(f"Run publish limit reached ({MAX_PUBLISHES}); clean up before another run.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", args.event_id):
        raise LabError("event-id must be 1-64 letters, digits, dot, underscore, or hyphen.")
    verify_topic(state)
    for kind in ("billing", "warehouse"):
        verify_queue(state, kind)
        found = find_subscription(state, kind)
        if not found:
            raise LabError(f"Missing owned {kind} subscription; refusing publish.")
    event = {"event_id": args.event_id, "kind": "order.created", "order_id": "1042"}
    result = aws("sns", "publish", "--topic-arn", state["topic"]["arn"],
                 "--message", json.dumps(event, separators=(",", ":")))
    state["publish_count"] += 1
    save_state(state)
    print(f"Published event_id={args.event_id} SNSMessageId={result.get('MessageId', 'unknown')}")
    print("Each queue receives its own SQS MessageId; fanout does not create a shared queue ID.")


def cmd_envelope(_args):
    state = load_state()
    check_account()
    verify_topic(state)
    billing = find_subscription(state, "billing")
    if not billing or billing[1].get("RawMessageDelivery") != "true":
        raise LabError("Billing subscription is not raw; refusing envelope demonstration.")
    found = find_subscription(state, "warehouse")
    if not found:
        raise LabError("Owned warehouse subscription not found; refusing mutation.")
    arn, attrs = found
    if attrs.get("RawMessageDelivery") != "false":
        verify_subscription(state, "warehouse", arn)
        aws("sns", "set-subscription-attributes", "--subscription-arn", arn,
            "--attribute-name", "RawMessageDelivery", "--attribute-value", "false")
    state["queues"]["warehouse"]["raw_message_delivery"] = False
    save_state(state)
    observed = verify_subscription(state, "warehouse", arn)
    if not observed or observed.get("RawMessageDelivery") != "false":
        raise LabError("Warehouse raw delivery did not change to false; journal retained.")
    print(f"Warehouse RawMessageDelivery={observed['RawMessageDelivery']}; "
          f"billing RawMessageDelivery={billing[1]['RawMessageDelivery']}.")


def pretty_event(body):
    try:
        parsed = json.loads(body)
    except (TypeError, json.JSONDecodeError):
        return body
    return json.dumps(parsed, indent=2)


def cmd_read(args):
    state = load_state()
    check_account()
    kind = args.queue
    verify_topic(state)
    url = resolve_queue(state, kind)
    verify_queue(state, kind, url)
    found = find_subscription(state, kind)
    if not found:
        raise LabError(f"Missing owned {kind} subscription; refusing receive.")
    raw_delivery = found[1].get("RawMessageDelivery") == "true"
    result = aws("sqs", "receive-message", "--queue-url", url,
                 "--max-number-of-messages", "1", "--wait-time-seconds", "2")
    messages = result.get("Messages", [])
    if not messages:
        print(f"Empty {kind} receive after two-second long poll; not proof queue is globally empty.")
        return
    message = messages[0]
    handle = message.get("ReceiptHandle")
    if not handle:
        raise LabError("Receive response lacked receipt handle; message left unacknowledged.")
    body = message.get("Body", "")
    envelope = None
    event_body = body
    if not raw_delivery:
        try:
            envelope = json.loads(body)
            event_body = envelope.get("Message", body)
        except (json.JSONDecodeError, AttributeError):
            envelope = None
    event_id = None
    try:
        parsed_event = json.loads(event_body)
        if isinstance(parsed_event, dict):
            event_id = parsed_event.get("event_id")
    except (TypeError, json.JSONDecodeError):
        pass
    # Keep receipt handle only in memory. Journal proof has no handle or credentials.
    print(f"Queue: {kind} | SQSMessageId: {message.get('MessageId', 'unknown')}")
    print(f"Delivery: {'raw SNS body' if raw_delivery else 'SNS envelope'}")
    if envelope is not None:
        print(f"SNSMessageId: {envelope.get('MessageId', 'unknown')}")
        selected = {key: envelope[key] for key in ("Type", "MessageId", "TopicArn", "Message")
                    if key in envelope}
        print("SNS envelope (selected fields):")
        print(json.dumps(selected, indent=2))
        print("Decoded application event:")
        print(pretty_event(event_body))
    else:
        print("Event body:")
        print(pretty_event(event_body))
    verify_queue(state, kind, url)
    aws("sqs", "delete-message", "--queue-url", url, "--receipt-handle", handle)
    record = {"queue": kind, "sqs_message_id": message.get("MessageId"),
              "sns_message_id": envelope.get("MessageId") if isinstance(envelope, dict) else None,
              "event_id": event_id, "raw_delivery": raw_delivery,
              "acknowledged_by_lab": True, "recorded_at_epoch": int(time.time())}
    state["deliveries"].append(record)
    save_state(state)
    print("Demo ack: DeleteMessage succeeded; no business work ran.")


def topic_missing(state):
    arn = state["topic"].get("arn") or expected_topic_arn(state)
    result = aws("sns", "get-topic-attributes", "--topic-arn", arn, missing="topic")
    if result is None:
        return True
    verify_topic(state, arn)  # Verify ownership before adopting or deleting.
    state["topic"]["arn"] = arn
    save_state(state)
    return False


def discover_subscription(state, kind):
    if topic_missing(state):
        return None
    return find_subscription(state, kind)


def cmd_down(_args):
    state = load_state()
    check_account()
    missing_queues = set()
    topic_gone = topic_missing(state)
    if not topic_gone:
        for kind in ("billing", "warehouse"):
            discovered = discover_subscription(state, kind)
            if not discovered:
                continue
            arn, _attrs = discovered
            verify_subscription(state, kind, arn, queue_may_be_absent=True)
            aws("sns", "unsubscribe", "--subscription-arn", arn)
            confirmed = False
            for attempt in range(CLEANUP_ATTEMPTS):
                if aws("sns", "get-subscription-attributes", "--subscription-arn", arn,
                       missing="subscription") is None:
                    confirmed = True
                    break
                if attempt + 1 < CLEANUP_ATTEMPTS:
                    time.sleep(CLEANUP_DELAY_SECONDS)
            if not confirmed:
                raise LabError(f"Unsubscribe not confirmed for {kind}; journal retained.")
            state["queues"][kind]["subscription_arn"] = None
            save_state(state)
            print(f"Unsubscribed owned {kind} endpoint.")
        remaining = None
        for attempt in range(SUBSCRIPTION_PROPAGATION_ATTEMPTS):
            remaining = subscription_rows(state)
            if not remaining:
                break
            expected_endpoints = {expected_queue_arn(state, kind) for kind in ("billing", "warehouse")}
            unexpected = [item for item in remaining if item.get("Endpoint") not in expected_endpoints]
            if unexpected:
                raise LabError("Unexpected subscription remains on owned topic; topic and journal retained.")
            if attempt + 1 < SUBSCRIPTION_PROPAGATION_ATTEMPTS:
                time.sleep(SUBSCRIPTION_PROPAGATION_DELAY_SECONDS)
        if remaining:
            raise LabError("Owned subscriptions remain after bounded wait; topic and journal retained.")
        verify_topic(state)
        aws("sns", "delete-topic", "--topic-arn", state["topic"]["arn"])
        for attempt in range(CLEANUP_ATTEMPTS):
            if aws("sns", "get-topic-attributes", "--topic-arn", state["topic"]["arn"],
                   missing="topic") is None:
                topic_gone = True
                break
            if attempt + 1 < CLEANUP_ATTEMPTS:
                time.sleep(CLEANUP_DELAY_SECONDS)
        if not topic_gone:
            raise LabError("Topic deletion not confirmed within 90 seconds; journal retained.")
        print("Deleted owned topic.")
    else:
        print("Topic already absent.")

    for kind in ("billing", "warehouse"):
        url = resolve_queue(state, kind, allow_missing=True)
        if url is None:
            missing_queues.add(kind)
            print(f"{kind} queue already absent.")
            continue
        verify_queue(state, kind, url)
        aws("sqs", "delete-queue", "--queue-url", url)
        gone = False
        for attempt in range(CLEANUP_ATTEMPTS):
            if queue_attributes(url, missing="queue") is None:
                gone = True
                break
            if attempt + 1 < CLEANUP_ATTEMPTS:
                time.sleep(CLEANUP_DELAY_SECONDS)
        if not gone:
            raise LabError(f"{kind} queue deletion not confirmed within 90 seconds; journal retained.")
        missing_queues.add(kind)
        print(f"Deleted owned {kind} queue.")
    if not topic_gone or missing_queues != {"billing", "warehouse"}:
        raise LabError("Not all owned resources confirmed absent; journal retained.")
    save_json_private(CLEANUP_RECEIPT, {
        "run_id": state["run_id"],
        "deleted_topic": state["topic"]["name"],
        "deleted_queues": [state["queues"][kind]["name"] for kind in ("billing", "warehouse")],
        "deliveries": state.get("deliveries", []),
        "confirmed_absent": True,
        "completed_at_epoch": int(time.time()),
    })
    STATE_FILE.unlink(missing_ok=True)
    print("Cleanup confirmed; local journal removed.")


def make_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, function in (("up", cmd_up), ("status", cmd_status), ("policy", cmd_policy),
                           ("envelope", cmd_envelope), ("down", cmd_down)):
        sub.add_parser(name).set_defaults(func=function)
    publish = sub.add_parser("publish")
    publish.add_argument("--event-id", default="order-1042")
    publish.set_defaults(func=cmd_publish)
    read = sub.add_parser("read")
    read.add_argument("queue", choices=("billing", "warehouse"))
    read.set_defaults(func=cmd_read)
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
