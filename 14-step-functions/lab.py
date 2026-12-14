#!/usr/bin/env python3
"""Local interpreter for a small Step Functions Standard workflow example."""

import json
import sys
from pathlib import Path


ASL_PATH = Path(__file__).with_name("workflow.asl.json")
SCENARIOS = {"success", "retry", "unsafe", "decline", "outage"}


class TaskError(Exception):
    def __init__(self, name: str, cause: str = "") -> None:
        super().__init__(cause)
        self.name = name


class OrderDemo:
    def __init__(self, scenario: str) -> None:
        self.scenario = scenario
        self.attempts = 0
        self.captures: dict[str, str] = {}
        self.charge_number = 0

    def charge(self, payload: dict) -> dict:
        self.attempts += 1
        key = payload.get("idempotencyKey")
        if self.scenario == "decline":
            print(f"task {self.attempts}: PaymentDeclined")
            raise TaskError("PaymentDeclined", "card declined")
        if self.scenario == "outage":
            print(f"task {self.attempts}: TransientError")
            raise TaskError("TransientError", "payment service unavailable")

        if key is None:
            key = f"unsafe-attempt-{self.attempts}"
        if key in self.captures:
            print(f"task {self.attempts}: reused capture")
            return {"status": "APPROVED", "chargeId": self.captures[key]}

        self.charge_number += 1
        charge_id = f"charge-{self.charge_number}"
        self.captures[key] = charge_id
        amount = float(payload["amount"])
        suffix = " (no key)" if payload.get("idempotencyKey") is None else ""
        print(f"task {self.attempts}: captured ${amount:.2f}{suffix}")
        if self.scenario in {"retry", "unsafe"} and self.attempts == 1:
            raise TaskError("TransientError", "reply lost after capture")
        return {"status": "APPROVED", "chargeId": charge_id}


def get_path(data: dict, path: str):
    value = data
    for component in path.removeprefix("$.").split("."):
        if not isinstance(value, dict) or component not in value:
            return None
        value = value[component]
    return value


def set_path(data: dict, path: str, value) -> None:
    parts = path.removeprefix("$.").split(".")
    target = data
    for part in parts[:-1]:
        target = target.setdefault(part, {})
    target[parts[-1]] = value


def matches(error_name: str, names: list[str]) -> bool:
    return error_name in names or "States.ALL" in names


def condition_matches(data: dict, rule: dict) -> bool:
    if "And" in rule:
        return all(condition_matches(data, part) for part in rule["And"])
    actual = get_path(data, rule["Variable"])
    if "IsPresent" in rule and (actual is not None) != rule["IsPresent"]:
        return False
    if "StringEquals" in rule and actual != rule["StringEquals"]:
        return False
    return True


def project(template: dict, data: dict) -> dict:
    """Resolve the flat JSONPath templates used in this lab."""
    return {
        key.removesuffix(".$"): get_path(data, value) if key.endswith(".$") else value
        for key, value in template.items()
    }


def merge(data: dict, state: dict, result: dict) -> dict:
    path = state.get("ResultPath", "$")
    if path == "$":
        return result
    if path is not None:
        set_path(data, path, result)
    return data


def execute(asl: dict, demo: OrderDemo, initial: dict) -> str:
    state_name = asl["StartAt"]
    data = dict(initial)
    states = asl["States"]
    while True:
        state = states[state_name]
        kind = state["Type"]
        if kind == "Task":
            retry_counts: dict[int, int] = {}
            while True:
                payload = project(state["Parameters"]["Payload"], data)
                if demo.scenario == "unsafe":
                    payload.pop("idempotencyKey", None)
                try:
                    response = {"Payload": demo.charge(payload)}
                    result = project(state["ResultSelector"], response)
                    data = merge(data, state, result)
                    state_name = state["Next"]
                    break
                except TaskError as error:
                    retry = next(
                        (
                            entry
                            for index, entry in enumerate(state.get("Retry", []))
                            if matches(error.name, entry["ErrorEquals"])
                            and retry_counts.get(index, 0) < entry.get("MaxAttempts", 3)
                        ),
                        None,
                    )
                    if retry is not None:
                        index = state["Retry"].index(retry)
                        retry_counts[index] = retry_counts.get(index, 0) + 1
                        count = retry_counts[index]
                        delay = retry["IntervalSeconds"] * retry.get("BackoffRate", 2) ** (count - 1)
                        print(f"retry {count}: {error.name}; wait {delay:g}s")
                        continue

                    catcher = next(
                        (entry for entry in state.get("Catch", [])
                         if matches(error.name, entry["ErrorEquals"])),
                        None,
                    )
                    if catcher is None:
                        raise
                    data = merge(
                        data, catcher,
                        {"Error": error.name, "Cause": str(error)},
                    )
                    state_name = catcher["Next"]
                    break
            continue

        if kind == "Choice":
            target = state.get("Default")
            for rule in state["Choices"]:
                if condition_matches(data, rule):
                    target = rule["Next"]
                    break
            if target is None:
                raise RuntimeError("Choice has no matching rule or Default")
            if target == "FulfillOrder":
                print("choice: APPROVED -> FulfillOrder")
            elif target == "RejectOrder":
                print("choice: DECLINED -> RejectOrder")
            elif target == "ManualReview":
                print("choice: ERROR -> ManualReview")
            state_name = target
            continue

        if kind == "Succeed":
            return state_name
        if kind == "Fail":
            raise RuntimeError(state["Error"])
        raise RuntimeError(f"unsupported state type: {kind}")


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in SCENARIOS:
        print("usage: python3 lab.py success|retry|unsafe|decline|outage")
        return 2
    scenario = sys.argv[1]
    asl = json.loads(ASL_PATH.read_text(encoding="utf-8"))
    demo = OrderDemo(scenario)
    print("execution: order-42")
    try:
        result = execute(asl, demo, {"orderId": "order-42", "amount": 25.00})
    except TaskError as error:
        print(f"execution failed: {error.name}")
        return 1
    if result == "FulfillOrder":
        label = "SHIPPED"
    elif result == "RejectOrder":
        label = "CANCELLED"
    else:
        label = "MANUAL_REVIEW"
    print(f"result: {label}; attempts={demo.attempts} captures={len(demo.captures)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
