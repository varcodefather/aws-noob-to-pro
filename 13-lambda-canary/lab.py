#!/usr/bin/env python3
"""Local, persistent Lambda alias canary lab. Makes no AWS calls."""

import argparse
import copy
import json
import random
import sys
from pathlib import Path


STATE_FILE = Path.cwd() / ".lab.json"
DEFAULT_STATE = {
    "primary": "41",
    "additional": None,
    "weight": 0.0,
    "tests": {},
}
CASES = [
    ("$20+5", 2000, 500),
    ("$20 free", 2000, 0),
    ("$40+5", 4000, 500),
]


def load_state() -> dict:
    if not STATE_FILE.exists():
        return copy.deepcopy(DEFAULT_STATE)
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if not isinstance(state, dict) or not {"primary", "additional", "weight", "tests"} <= state.keys():
            raise ValueError("invalid state shape")
        return state
    except (OSError, json.JSONDecodeError, ValueError) as error:
        raise ValueError(f"bad .lab.json: {error}") from error


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def version_total(version: str, item_cents: int, postage_cents: int) -> int:
    if version == "42":
        return item_cents + 2 * postage_cents
    return item_cents + postage_cents


def dollars(cents: int) -> str:
    return f"${cents // 100}.{cents % 100:02d}"


def route(alias: dict, rng: random.Random) -> str:
    additional = alias["additional"]
    if additional and rng.random() < alias["weight"]:
        return additional
    return alias["primary"]


def cmd_reset(_: argparse.Namespace, state: dict) -> int:
    state.clear()
    state.update(copy.deepcopy(DEFAULT_STATE))
    save_state(state)
    print("reset: live -> v41; no canary")
    return 0


def cmd_status(_: argparse.Namespace, state: dict) -> int:
    if state["additional"]:
        print(f"live: v{state['primary']} + {state['weight']:.0%} v{state['additional']}")
    else:
        print(f"live: v{state['primary']} only")
    for version in ("41", "42", "43"):
        result = state["tests"].get(version)
        label = "not run" if result is None else ("PASS" if result else "FAIL")
        print(f"test v{version}: {label}")
    return 0


def cmd_split(args: argparse.Namespace, state: dict) -> int:
    if not 1 <= args.percent <= 99:
        print("error: weight must be 1 through 99")
        return 2
    if args.version not in {"42", "43"}:
        print("error: canary version must be 42 or 43")
        return 2
    if state["primary"] == args.version:
        print("error: canary version already primary")
        return 2
    state["additional"] = args.version
    state["weight"] = args.percent / 100
    save_state(state)
    print(f"split: v{state['primary']} + {args.percent}% v{args.version}")
    return 0


def cmd_sample(args: argparse.Namespace, state: dict) -> int:
    if args.calls < 1:
        print("error: calls must be positive")
        return 2
    rng = random.Random(args.seed)
    counts = {"41": 0, "42": 0, "43": 0}
    wrong = {"41": 0, "42": 0, "43": 0}
    choices = []
    for index in range(args.calls):
        version = route(state, rng)
        counts[version] += 1
        item_cents, postage_cents = CASES[0][1:]
        if version_total(version, item_cents, postage_cents) != item_cents + postage_cents:
            wrong[version] += 1
        if index < 10:
            choices.append(version)
    print(f"sample: {args.calls} calls; seed={args.seed}")
    for version in ("41", "42", "43"):
        print(f"v{version}: calls={counts[version]} wrong={wrong[version]}")
    if choices:
        print("first routes: " + " ".join(choices))
    return 0


def cmd_rollback(_: argparse.Namespace, state: dict) -> int:
    state["primary"] = "41"
    state["additional"] = None
    state["weight"] = 0.0
    save_state(state)
    print("rollback: live -> v41; canary removed")
    return 0


def cmd_test(args: argparse.Namespace, state: dict) -> int:
    version = args.version
    passed = True
    print(f"test v{version}: order totals")
    for (label, item_cents, postage_cents), expected in zip(CASES, (2500, 2000, 4500), strict=True):
        actual = version_total(version, item_cents, postage_cents)
        ok = actual == expected
        passed = passed and ok
        print(f"{label}: want {dollars(expected)} got {dollars(actual)} {'PASS' if ok else 'FAIL'}")
    state["tests"][version] = passed
    save_state(state)
    print(f"result: {'PASS' if passed else 'FAIL'}")
    return 0


def cmd_promote(args: argparse.Namespace, state: dict) -> int:
    version = args.version
    if state["tests"].get(version) is not True:
        result = state["tests"].get(version)
        reason = "test failed" if result is False else "test not run"
        print(f"rejected: v{version} {reason}")
        return 1
    state["primary"] = version
    state["additional"] = None
    state["weight"] = 0.0
    save_state(state)
    print(f"promoted: live -> v{version}; canary removed")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("reset", "status", "rollback"):
        commands.add_parser(name)
    split = commands.add_parser("split")
    split.add_argument("percent", type=int)
    split.add_argument("--version", default="42")
    sample = commands.add_parser("sample")
    sample.add_argument("calls", type=int)
    sample.add_argument("--seed", type=int, default=7)
    test = commands.add_parser("test")
    test.add_argument("version", choices=("41", "42", "43"))
    promote = commands.add_parser("promote")
    promote.add_argument("version", choices=("42", "43"))
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        state = load_state()
    except ValueError as error:
        print(f"error: {error}")
        return 2
    action = {
        "reset": cmd_reset,
        "status": cmd_status,
        "split": cmd_split,
        "sample": cmd_sample,
        "rollback": cmd_rollback,
        "test": cmd_test,
        "promote": cmd_promote,
    }[args.command]
    return action(args, state)


if __name__ == "__main__":
    sys.exit(main())
