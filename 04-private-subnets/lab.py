#!/usr/bin/env python3
"""Create, inspect, repair, and remove this lab's exact AWS VPC resources."""

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE_PATH = HERE / "lab-state.json"
ENV_PATH = HERE / "lab.env"
PROJECT = "varcodefather-private-subnets"
DEFAULT_REGION = "ap-southeast-2"
VPC_CIDR = "10.66.0.0/16"
SUBNETS = {
    "app": {"cidr": "10.66.1.0/24", "env": "APP_SUBNET"},
    "spare": {"cidr": "10.66.2.0/24", "env": "SPARE_SUBNET"},
}
ROUTE_TABLES = {
    "app": {"env": "APP_RT", "subnet": "app"},
    "spare": {"env": "SPARE_RT", "subnet": "spare"},
}
NOT_FOUND_CODES = (
    "InvalidVpcID.NotFound",
    "InvalidSubnetID.NotFound",
    "InvalidRouteTableID.NotFound",
    "InvalidVpcEndpointId.NotFound",
)


class LabError(Exception):
    pass


class AwsError(LabError):
    def __init__(self, operation, message, code=None):
        super().__init__(message)
        self.operation = operation
        self.code = code


def cli_path():
    override = os.environ.get("AWS_CLI")
    if override:
        path = Path(override)
        if not path.is_absolute() or not path.is_file() or not os.access(path, os.X_OK):
            raise LabError("AWS_CLI must name an executable absolute host path.")
        return str(path)
    found = shutil.which("aws")
    if not found:
        raise LabError("AWS CLI not found. Set AWS_CLI to its absolute executable path.")
    return found


def require_profile():
    if not os.environ.get("AWS_PROFILE"):
        raise LabError("Set AWS_PROFILE to an existing authenticated CLI profile first.")


def aws_json(region, *args):
    command = [cli_path(), *args, "--region", region, "--output", "json", "--no-cli-pager"]
    result = subprocess.run(command, text=True, capture_output=True, check=False)
    if result.returncode:
        match = re.search(r"\(([^)]+)\)", result.stderr)
        code = match.group(1) if match else None
        raise AwsError(" ".join(args[:2]), result.stderr.strip() or "AWS CLI command failed", code)
    try:
        return json.loads(result.stdout) if result.stdout.strip() else {}
    except json.JSONDecodeError as exc:
        raise LabError(f"AWS CLI returned invalid JSON for {' '.join(args[:2])}.") from exc


def account_id(region):
    require_profile()
    result = aws_json(region, "sts", "get-caller-identity")
    account = result.get("Account")
    if not isinstance(account, str) or not account.isdigit():
        raise LabError("STS did not return an account ID; no lab mutation was made.")
    return account


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temp = Path(temp_name)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        os.chmod(path, 0o600)
    finally:
        if temp.exists():
            temp.unlink()


def save_state(state):
    atomic_write(STATE_PATH, json.dumps(state, indent=2) + "\n")


def env_values(state):
    values = {"AWS_DEFAULT_REGION": state["region"]}
    if state.get("vpc_id"):
        values["VPC"] = state["vpc_id"]
    for key, config in SUBNETS.items():
        value = state.get("subnets", {}).get(key, {}).get("id")
        if value:
            values[config["env"]] = value
    for key, config in ROUTE_TABLES.items():
        value = state.get("route_tables", {}).get(key, {}).get("id")
        if value:
            values[config["env"]] = value
    if state.get("endpoint_id"):
        values["ENDPOINT"] = state["endpoint_id"]
    return values


def save_env(state):
    lines = [f"export {name}={shlex.quote(value)}" for name, value in env_values(state).items()]
    atomic_write(ENV_PATH, "\n".join(lines) + "\n")


def checkpoint(state):
    save_state(state)
    save_env(state)


def load_state():
    require_profile()
    if not STATE_PATH.is_file():
        raise LabError("No lab-state.json found. Run `python3 lab.py up` first.")
    try:
        state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LabError("lab-state.json is unreadable; preserve it and inspect before proceeding.") from exc
    if state.get("project") != PROJECT or not state.get("run_id") or not state.get("account_id"):
        raise LabError("State file is incomplete or belongs to another project; no AWS call was made.")
    return state


def assert_account(state):
    actual = account_id(state["region"])
    if actual != state["account_id"]:
        raise LabError("AWS_PROFILE resolves to a different account than this lab journal. No mutation made.")


def tags_for(state):
    return {"Project": PROJECT, "LabRun": state["run_id"]}


def owns_tags(resource, state):
    actual = {tag.get("Key"): tag.get("Value") for tag in resource.get("Tags", [])}
    expected = tags_for(state)
    if any(actual.get(key) != value for key, value in expected.items()):
        raise LabError("Resource ownership tags do not match this lab journal; refusing mutation.")


def describe_vpc(state, missing_ok=False):
    vpc_id = state.get("vpc_id")
    if not vpc_id:
        if missing_ok:
            return None
        raise LabError("Journal has no VPC ID.")
    try:
        result = aws_json(state["region"], "ec2", "describe-vpcs", "--vpc-ids", vpc_id)
    except AwsError as exc:
        if missing_ok and exc.code == "InvalidVpcID.NotFound":
            return None
        raise
    rows = result.get("Vpcs", [])
    if len(rows) != 1:
        if missing_ok and not rows:
            return None
        raise LabError("Expected exact VPC ID was not returned.")
    vpc = rows[0]
    if vpc.get('IsDefault'):
        raise LabError('Default VPC is never a lab cleanup target.')
    owns_tags(vpc, state)
    return vpc


def verify_vpc(state, missing_ok=False):
    vpc = describe_vpc(state, missing_ok=missing_ok)
    if vpc is None:
        return None
    return vpc


def assert_owned_vpc(state):
    assert_account(state)
    if verify_vpc(state) is None:
        raise LabError("Recorded VPC is missing; no mutation made.")


def exactly_one(rows, label, identifier):
    if len(rows) != 1 or rows[0].get(identifier) is None:
        raise LabError(f"Could not verify exact {label} from AWS response.")
    return rows[0]


def get_subnet(state, subnet_id, missing_ok=False):
    try:
        data = aws_json(state["region"], "ec2", "describe-subnets", "--subnet-ids", subnet_id)
    except AwsError as exc:
        if missing_ok and exc.code == "InvalidSubnetID.NotFound":
            return None
        raise
    rows = data.get("Subnets", [])
    if not rows and missing_ok:
        return None
    subnet = exactly_one(rows, "subnet", "SubnetId")
    if subnet.get("VpcId") != state.get("vpc_id"):
        raise LabError("Subnet is outside the journaled VPC; refusing mutation.")
    owns_tags(subnet, state)
    return subnet


def get_route_table(state, route_table_id, missing_ok=False):
    try:
        data = aws_json(state["region"], "ec2", "describe-route-tables", "--route-table-ids", route_table_id)
    except AwsError as exc:
        if missing_ok and exc.code == "InvalidRouteTableID.NotFound":
            return None
        raise
    rows = data.get("RouteTables", [])
    if not rows and missing_ok:
        return None
    table = exactly_one(rows, "route table", "RouteTableId")
    if table.get("VpcId") != state.get("vpc_id") or any(x.get('Main') for x in table.get('Associations', [])):
        raise LabError("Route table is not a custom table in the journaled VPC; refusing mutation.")
    owns_tags(table, state)
    return table


def get_endpoint(state, endpoint_id, missing_ok=False):
    try:
        data = aws_json(state["region"], "ec2", "describe-vpc-endpoints", "--vpc-endpoint-ids", endpoint_id)
    except AwsError as exc:
        if missing_ok and exc.code == "InvalidVpcEndpointId.NotFound":
            return None
        raise
    rows = data.get("VpcEndpoints", [])
    if not rows and missing_ok:
        return None
    endpoint = exactly_one(rows, "VPC endpoint", "VpcEndpointId")
    if endpoint.get("VpcId") != state.get("vpc_id"):
        raise LabError("Endpoint is outside the journaled VPC; refusing mutation.")
    owns_tags(endpoint, state)
    return endpoint


def mutation_guard(state, resource=None):
    assert_owned_vpc(state)
    if resource:
        kind, identifier = resource
        if kind == "subnet":
            get_subnet(state, identifier)
        elif kind == "route_table":
            get_route_table(state, identifier)
        elif kind == "endpoint":
            get_endpoint(state, identifier)
        else:
            raise LabError("Unknown resource type in mutation guard.")


def tag_spec(resource_type, state):
    tags = [{"Key": key, "Value": value} for key, value in tags_for(state).items()]
    return json.dumps([{"ResourceType": resource_type, "Tags": tags}])


def create_state(region, account):
    return {
        "version": 1,
        "project": PROJECT,
        "run_id": str(uuid.uuid4()),
        "account_id": account,
        "region": region,
        "status": "creating",
        "vpc_id": None,
        "subnets": {key: {"id": None} for key in SUBNETS},
        "route_tables": {key: {"id": None, "association_id": None} for key in ROUTE_TABLES},
        "endpoint_id": None,
    }


def record_create(state, path, key, identifier):
    path[key] = identifier
    checkpoint(state)


def get_two_azs(region):
    response = aws_json(region, "ec2", "describe-availability-zones", "--filters", "Name=state,Values=available")
    zones = sorted({item["ZoneName"] for item in response.get("AvailabilityZones", []) if item.get("ZoneName")})
    if len(zones) < 2:
        raise LabError("Fewer than two available AZs found; no VPC resources created.")
    return zones[:2]


def create_lab(state):
    # The initial VPC is the only mutation without a pre-existing VPC tag to check.
    assert_account(state)
    result = aws_json(
        state["region"], "ec2", "create-vpc", "--cidr-block", VPC_CIDR,
        "--tag-specifications", tag_spec("vpc", state),
    )
    vpc_id = result.get("Vpc", {}).get("VpcId")
    if not vpc_id:
        raise LabError("CreateVpc returned no VPC ID; inspect AWS console before retrying.")
    state["vpc_id"] = vpc_id
    checkpoint(state)
    verify_vpc(state)

    zones = state.get("availability_zones") or get_two_azs(state["region"])
    for (key, config), zone in zip(SUBNETS.items(), zones):
        mutation_guard(state)
        result = aws_json(
            state["region"], "ec2", "create-subnet", "--vpc-id", state["vpc_id"],
            "--cidr-block", config["cidr"], "--availability-zone", zone,
            "--tag-specifications", tag_spec("subnet", state),
        )
        subnet_id = result.get("Subnet", {}).get("SubnetId")
        if not subnet_id:
            raise LabError("CreateSubnet returned no ID; journal retained for review.")
        state["subnets"][key] = {"id": subnet_id, "availability_zone": zone, "cidr": config["cidr"]}
        checkpoint(state)
        mutation_guard(state, ("subnet", subnet_id))
        aws_json(state["region"], "ec2", "modify-subnet-attribute", "--subnet-id", subnet_id, "--no-map-public-ip-on-launch")

    for key, config in ROUTE_TABLES.items():
        mutation_guard(state)
        result = aws_json(
            state["region"], "ec2", "create-route-table", "--vpc-id", state["vpc_id"],
            "--tag-specifications", tag_spec("route-table", state),
        )
        table_id = result.get("RouteTable", {}).get("RouteTableId")
        if not table_id:
            raise LabError("CreateRouteTable returned no ID; journal retained for review.")
        state["route_tables"][key]["id"] = table_id
        checkpoint(state)
        mutation_guard(state, ("route_table", table_id))
        subnet_id = state["subnets"][config["subnet"]]["id"]
        get_subnet(state, subnet_id)
        result = aws_json(
            state["region"], "ec2", "associate-route-table",
            "--route-table-id", table_id, "--subnet-id", subnet_id,
        )
        association_id = result.get("AssociationId")
        if not association_id:
            raise LabError("AssociateRouteTable returned no association ID; journal retained.")
        state["route_tables"][key]["association_id"] = association_id
        checkpoint(state)

    app_rt = state["route_tables"]["app"]["id"]
    spare_rt = state["route_tables"]["spare"]["id"]
    mutation_guard(state, ("route_table", spare_rt))
    get_route_table(state, app_rt)
    endpoint = aws_json(
        state["region"], "ec2", "create-vpc-endpoint",
        "--vpc-id", state["vpc_id"],
        "--vpc-endpoint-type", "Gateway",
        "--service-name", f"com.amazonaws.{state['region']}.s3",
        "--route-table-ids", spare_rt,
        "--tag-specifications", tag_spec("vpc-endpoint", state),
    ).get("VpcEndpoint", {})
    endpoint_id = endpoint.get("VpcEndpointId")
    if not endpoint_id:
        raise LabError("CreateVpcEndpoint returned no ID; journal retained for review.")
    state["endpoint_id"] = endpoint_id
    checkpoint(state)
    mutation_guard(state, ("endpoint", endpoint_id))
    wait_endpoint(state, endpoint_id, "available")
    state["status"] = "ready"
    checkpoint(state)


def wait_endpoint(state, endpoint_id, desired):
    for _ in range(30):
        endpoint = get_endpoint(state, endpoint_id, missing_ok=(desired == "deleted"))
        if endpoint is None:
            if desired == "deleted":
                return
        elif endpoint.get("State") == desired:
            return
        elif desired == "available" and endpoint.get("State") in {"failed", "rejected", "deleted"}:
            raise LabError(f"Endpoint entered state {endpoint.get('State')}; journal retained.")
        time.sleep(2)
    raise LabError(f"Timed out waiting for endpoint to become {desired}.")


def route_table_status(state, key):
    table_id = state.get("route_tables", {}).get(key, {}).get("id")
    if not table_id:
        return {"route_table_id": None, "associations": [], "routes": []}
    table = get_route_table(state, table_id)
    associations = [
        {
            "association_id": item.get("RouteTableAssociationId"),
            "subnet_id": item.get("SubnetId"),
            "main": item.get("Main", False),
        }
        for item in table.get("Associations", [])
    ]
    routes = []
    for route in table.get("Routes", []):
        target = next((route.get(name) for name in (
            "GatewayId", "VpcEndpointId", "NatGatewayId", "TransitGatewayId",
            "NetworkInterfaceId", "InstanceId", "EgressOnlyInternetGatewayId",
        ) if route.get(name)), None)
        routes.append({
            "destination_cidr_block": route.get("DestinationCidrBlock"),
            "destination_prefix_list_id": route.get("DestinationPrefixListId"),
            "target": target,
            "state": route.get("State"),
        })
    return {"route_table_id": table_id, "associations": associations, "routes": routes}


def status(state, as_json=False):
    assert_account(state)
    verify_vpc(state)
    result = {"region": state["region"], "route_tables": {}}
    for key in ROUTE_TABLES:
        result["route_tables"][key] = route_table_status(state, key)
    endpoint_id = state.get("endpoint_id")
    if endpoint_id:
        endpoint = get_endpoint(state, endpoint_id, missing_ok=True)
        result["endpoint"] = {
            "id": endpoint_id,
            "state": endpoint.get("State") if endpoint else "absent",
            "associated_route_table_ids": endpoint.get("RouteTableIds", []) if endpoint else [],
        }
    if as_json:
        print(json.dumps(result, indent=2))
        return
    print(f"Region: {result['region']}")
    endpoint = result.get('endpoint', {})
    print(f"S3 gateway endpoint: {endpoint.get('id', 'not created')} ({endpoint.get('state', '-')})")
    for role, table in result['route_tables'].items():
        print(f"\n{role.upper()} table: {table['route_table_id']}")
        for association in table['associations']:
            print(f"  Subnet: {association['subnet_id']}  Main: {association['main']}")
            print(f"  Association: {association['association_id']}")
        print('  Destination                 Target                         State')
        for route in table['routes']:
            destination = route['destination_prefix_list_id'] or route['destination_cidr_block'] or '-'
            print(f"  {destination:<27} {str(route['target']):<30} {route['state']}")


def fix(state):
    endpoint_id = state.get("endpoint_id")
    app_rt = state.get("route_tables", {}).get("app", {}).get("id")
    spare_rt = state.get("route_tables", {}).get("spare", {}).get("id")
    if not all((endpoint_id, app_rt, spare_rt)):
        raise LabError("Journal is incomplete; use down to clean the partial lab.")
    mutation_guard(state, ("endpoint", endpoint_id))
    get_route_table(state, app_rt)
    get_route_table(state, spare_rt)
    endpoint = get_endpoint(state, endpoint_id)
    current = set(endpoint.get("RouteTableIds", []))
    if current == {app_rt}:
        print("Endpoint already associated with APP_RT; verifying current routes.")
        status(state)
        return
    if current != {spare_rt}:
        raise LabError("Endpoint route-table associations differ from journal; refusing to modify.")
    mutation_guard(state, ("endpoint", endpoint_id))
    aws_json(
        state["region"], "ec2", "modify-vpc-endpoint",
        "--vpc-endpoint-id", endpoint_id,
        "--add-route-table-ids", app_rt,
        "--remove-route-table-ids", spare_rt,
    )
    mutation_guard(state, ("endpoint", endpoint_id))
    endpoint = get_endpoint(state, endpoint_id)
    if set(endpoint.get("RouteTableIds", [])) != {app_rt}:
        raise LabError("Endpoint association did not reach expected APP_RT-only state; journal retained.")
    checkpoint(state)
    status(state)


def not_found(exc):
    return exc.code in NOT_FOUND_CODES


def disassociate_recorded(state, key):
    record = state["route_tables"].get(key, {})
    table_id = record.get("id")
    association_id = record.get("association_id")
    if not table_id or not association_id:
        return
    table = get_route_table(state, table_id, missing_ok=True)
    if table is None:
        return
    matches = [item for item in table.get("Associations", []) if item.get("RouteTableAssociationId") == association_id]
    if not matches:
        return
    association = matches[0]
    if association.get("Main") or association.get("SubnetId") != state["subnets"][ROUTE_TABLES[key]["subnet"]].get("id"):
        raise LabError("Recorded route-table association no longer matches; refusing disassociation.")
    mutation_guard(state, ("route_table", table_id))
    get_subnet(state, association["SubnetId"])
    aws_json(state["region"], "ec2", "disassociate-route-table", "--association-id", association_id)


def delete_subnet(state, key):
    subnet_id = state.get("subnets", {}).get(key, {}).get("id")
    if not subnet_id:
        return
    try:
        subnet = get_subnet(state, subnet_id, missing_ok=True)
    except AwsError as exc:
        if not_found(exc):
            return
        raise
    if subnet is None:
        return
    mutation_guard(state, ("subnet", subnet_id))
    aws_json(state["region"], "ec2", "delete-subnet", "--subnet-id", subnet_id)


def delete_route_table(state, key):
    table_id = state.get("route_tables", {}).get(key, {}).get("id")
    if not table_id:
        return
    try:
        table = get_route_table(state, table_id, missing_ok=True)
    except AwsError as exc:
        if not_found(exc):
            return
        raise
    if table is None:
        return
    if table.get("Associations"):
        raise LabError("Custom route table still has associations; journal retained for retry.")
    mutation_guard(state, ("route_table", table_id))
    aws_json(state["region"], "ec2", "delete-route-table", "--route-table-id", table_id)


def cleanup(state):
    vpc_id = state.get("vpc_id")
    if not vpc_id:
        raise LabError('VPC creation outcome is not journaled. Preserve LabRun tags and journal for exact-ID recovery; no cleanup targets guessed.')
    assert_account(state)
    vpc = verify_vpc(state, missing_ok=True)
    if vpc is None:
        verify_removed(state)
        remove_local_state()
        return
    endpoint_id = state.get("endpoint_id")
    if endpoint_id:
        endpoint = get_endpoint(state, endpoint_id, missing_ok=True)
        if endpoint:
            mutation_guard(state, ("endpoint", endpoint_id))
            response = aws_json(state["region"], "ec2", "delete-vpc-endpoints", "--vpc-endpoint-ids", endpoint_id)
            failures = response.get("Unsuccessful", [])
            if failures:
                raise LabError("AWS did not delete the recorded endpoint; journal retained.")
            wait_endpoint(state, endpoint_id, "deleted")
    for key in ROUTE_TABLES:
        disassociate_recorded(state, key)
    for key in SUBNETS:
        delete_subnet(state, key)
    for key in ROUTE_TABLES:
        delete_route_table(state, key)
    # Recheck current account and VPC ownership immediately before the final deletion.
    mutation_guard(state)
    aws_json(state["region"], "ec2", "delete-vpc", "--vpc-id", vpc_id)
    verify_removed(state)
    remove_local_state()


def verify_removed(state):
    """Re-describe only journaled IDs; successful deletes alone are not evidence."""
    resources = []
    if state.get('vpc_id'):
        resources.append(('VPC', state['vpc_id'], 'describe-vpcs', '--vpc-ids', 'Vpcs'))
    if state.get('endpoint_id'):
        resources.append(('endpoint', state['endpoint_id'], 'describe-vpc-endpoints', '--vpc-endpoint-ids', 'VpcEndpoints'))
    for item in state.get('subnets', {}).values():
        if item.get('id'):
            resources.append(('subnet', item['id'], 'describe-subnets', '--subnet-ids', 'Subnets'))
    for item in state.get('route_tables', {}).values():
        if item.get('id'):
            resources.append(('route table', item['id'], 'describe-route-tables', '--route-table-ids', 'RouteTables'))
    verified = []
    for kind, identifier, operation, flag, key in resources:
        for attempt in range(10):
            try:
                rows = aws_json(state['region'], 'ec2', operation, flag, identifier).get(key, [])
                gone = not rows or (kind == 'endpoint' and all(x.get('State') == 'deleted' for x in rows))
            except AwsError as error:
                if not not_found(error):
                    raise
                gone = True
            if gone:
                verified.append(dict(kind=kind, id=identifier, deleted=True))
                print(f"Verified deleted: {kind} {identifier}")
                break
            if attempt == 9:
                raise LabError(f"Deletion not verified for {kind} {identifier}; journal retained.")
            time.sleep(2)
    atomic_write(HERE / 'cleanup-receipt.json', json.dumps(dict(
        project=PROJECT, run_id=state['run_id'], region=state['region'],
        verified_unix=time.time(), all_recorded_resources_deleted=True, resources=verified), indent=2)+'\n')


def remove_local_state():
    for path in (STATE_PATH, ENV_PATH):
        try:
            path.unlink()
        except FileNotFoundError:
            pass


def up():
    require_profile()
    if STATE_PATH.exists() or ENV_PATH.exists():
        raise LabError("lab-state.json or lab.env already exists. Never overwrite a prior journal; inspect it and use down.")
    cli_path()
    region = os.environ.get("AWS_DEFAULT_REGION", DEFAULT_REGION)
    if not re.fullmatch(r"[a-z]{2}(?:-[a-z]+)+-\d", region):
        raise LabError("AWS_DEFAULT_REGION is not a valid-looking AWS region.")
    account = account_id(region)
    # Discover AZs before journaling or creating resources.
    zones = get_two_azs(region)
    state = create_state(region, account)
    state["availability_zones"] = zones
    save_state(state)
    save_env(state)
    try:
        # create_lab selects AZs itself only when needed by subnet creation.
        create_lab(state)
        print("Lab created. Local journal holds exact resource IDs; run `python3 lab.py status`.")
        status(state)
    except BaseException as exc:
        state["status"] = "cleanup_after_up_failure"
        state["last_error"] = type(exc).__name__
        try:
            checkpoint(state)
            cleanup(state)
        except BaseException:
            state["status"] = "cleanup_blocked"
            checkpoint(state)
            print("Setup failed; cleanup remains blocked. Journal preserved. Resolve issue, then run `python3 lab.py down`.", file=sys.stderr)
        if isinstance(exc, KeyboardInterrupt):
            raise SystemExit(130)
        if isinstance(exc, SystemExit):
            raise
        cause = f'{exc.operation} ({exc.code})' if isinstance(exc, AwsError) else type(exc).__name__
        raise LabError(f"Setup failed at {cause}. Exact cleanup was attempted; inspect journal/status before retrying.") from exc


def down():
    state = load_state()
    state["status"] = "cleaning"
    save_state(state)
    try:
        cleanup(state)
        print("Recorded lab resources removed; local journal cleared.")
    except BaseException as exc:
        state["status"] = "cleanup_blocked"
        state["last_error"] = type(exc).__name__
        save_state(state)
        print("Cleanup incomplete. Journal preserved; fix the cause and retry `python3 lab.py down`.", file=sys.stderr)
        if isinstance(exc, KeyboardInterrupt):
            raise SystemExit(130)
        if isinstance(exc, SystemExit):
            raise
        raise LabError("Cleanup stopped safely; local journal retained.") from exc


def main():
    parser = argparse.ArgumentParser(description="Manage only the tagged private-subnet route lab resources.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("up", help="create the isolated route-table lab")
    status_parser = subparsers.add_parser("status", help="show current AWS route rows")
    status_parser.add_argument('--json', action='store_true', help='full structured route evidence')
    subparsers.add_parser("fix", help="move the endpoint association to APP_RT")
    subparsers.add_parser("down", help="delete only IDs recorded in the local journal")
    args = parser.parse_args()
    try:
        if args.command == "up":
            up()
        elif args.command == "status":
            status(load_state(), as_json=args.json)
        elif args.command == "fix":
            fix(load_state())
        elif args.command == "down":
            down()
    except (LabError, AwsError) as exc:
        if isinstance(exc, AwsError):
            code = f" ({exc.code})" if exc.code else ""
            print(f"AWS CLI {exc.operation} failed{code}; no broad cleanup was attempted.", file=sys.stderr)
        else:
            print(str(exc), file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
