#!/usr/bin/env python3
"""Deterministic local model of a Lambda weighted-alias canary."""

import random
from collections import Counter
from dataclasses import dataclass


POSTAGE = 5.00
ITEM_PRICE = 20.00
EXPECTED = 25.00
SEED = 7
CANARY_WEIGHT = 0.10


@dataclass
class Alias:
    primary_version: str = "41"
    additional_version: str | None = "42"
    additional_weight: float = CANARY_WEIGHT

    def route(self, rng: random.Random) -> str:
        if self.additional_version and rng.random() < self.additional_weight:
            return self.additional_version
        return self.primary_version

    def rollback(self) -> None:
        self.primary_version = "41"
        self.additional_version = None
        self.additional_weight = 0.0


def run_sample(calls: int, alias: Alias) -> dict:
    # Restart the same sequence for each sample. Results repeat exactly.
    rng = random.Random(SEED)
    versions = Counter()
    wrong = Counter()
    lambda_errors = 0
    excess_quoted = 0.0

    for _ in range(calls):
        version = alias.route(rng)
        versions[version] += 1
        # Both versions return successfully. v42 applies postage twice.
        subtotal = ITEM_PRICE + (POSTAGE if version == "42" else 0)
        quoted = subtotal + POSTAGE
        if quoted != EXPECTED:
            wrong[version] += 1
            excess_quoted += quoted - EXPECTED

    return {
        "versions": versions,
        "wrong": wrong,
        "lambda_errors": lambda_errors,
        "excess_quoted": excess_quoted,
    }


def show_sample(calls: int, alias: Alias) -> None:
    result = run_sample(calls, alias)
    versions = result["versions"]
    wrong = result["wrong"]
    total_wrong = sum(wrong.values())
    percent = 100 * total_wrong / calls
    routing = "10% configured weight" if alias.additional_version else "v41 only after rollback"
    print(f"{calls} calls ({routing})")
    print(f"  routed: v41={versions['41']}, v42={versions['42']}")
    print(f"  incorrect totals: v41={wrong['41']}, v42={wrong['42']}, overall={total_wrong}/{calls} ({percent:.1f}%)")
    print(f"  Lambda Errors: {result['lambda_errors']} (handler returned successfully)")
    if alias.additional_version:
        print(f"  example order: correct ${EXPECTED:.2f}, v42 quotes ${EXPECTED + POSTAGE:.2f}")
    print(f"  excess postage: ${result['excess_quoted']:.2f}\n")


def main() -> None:
    alias = Alias()
    print("Alias live: v41 primary; v42 additional at 10%\n")
    show_sample(10, alias)
    show_sample(1000, alias)

    print("Detected incorrect totals; rollback alias to v41")
    alias.rollback()
    print(f"  alias live: v{alias.primary_version}; no additional version")
    show_sample(10, alias)


if __name__ == "__main__":
    main()
