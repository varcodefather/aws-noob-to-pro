#!/usr/bin/env python3
"""Model SQS standard-queue batch retries and kitchen order deduplication."""

import argparse
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Message:
    message_id: str
    order_number: str
    product_code: str


@dataclass
class Kitchen:
    dedupe: bool
    accepted: list[str] = field(default_factory=list)
    accepted_keys: dict[str, str] = field(default_factory=dict)

    def accept(self, message: Message) -> str:
        if self.dedupe and message.order_number in self.accepted_keys:
            return f"duplicate #{message.order_number}: reuse {self.accepted_keys[message.order_number]}"
        ticket = f"ticket-{len(self.accepted) + 1}"
        self.accepted.append(message.order_number)
        self.accepted_keys[message.order_number] = ticket
        return f"accepted #{message.order_number}: {ticket}"


@dataclass
class Processor:
    kitchen: Kitchen
    failed_lookup_once: set[str] = field(default_factory=lambda: {"msg-B"})
    attempts: list[str] = field(default_factory=list)
    kitchen_events: list[str] = field(default_factory=list)

    def handle(self, message: Message) -> None:
        self.attempts.append(message.message_id)
        if message.message_id in self.failed_lookup_once:
            self.failed_lookup_once.remove(message.message_id)
            raise TimeoutError("product lookup timed out at B")
        self.kitchen_events.append(self.kitchen.accept(message))


def invoke(processor: Processor, batch: list[Message], partial: bool) -> dict:
    """Return invocation response; uncaught failure aborts loop at B."""
    failures = []
    for message in batch:
        try:
            processor.handle(message)
        except TimeoutError:
            if not partial:
                raise
            failures.append({"itemIdentifier": message.message_id})
    return {"batchItemFailures": failures}


def simulate(partial: bool, dedupe: bool) -> tuple[Processor, list[dict]]:
    processor = Processor(Kitchen(dedupe=dedupe))
    original = [
        Message("msg-A", "42", "coffee"),
        Message("msg-B", "43", "tea"),
        Message("msg-C", "44", "cake"),
    ]
    pending = original
    responses = []
    while pending:
        try:
            response = invoke(processor, pending, partial)
        except TimeoutError as error:
            # Local test harness records the exception outside the handler.
            response = {"uncaught_exception": str(error)}
        responses.append(response)
        if "uncaught_exception" in response:
            failed_ids = {message.message_id for message in original}
        else:
            failed_ids = {item["itemIdentifier"] for item in response["batchItemFailures"]}
        pending = [message for message in original if message.message_id in failed_ids]
    return processor, responses


def show(title: str, processor: Processor, responses: list[dict]) -> None:
    print(title)
    print("  attempts: " + " -> ".join(processor.attempts))
    print("  Invocation outcomes:")
    for response in responses:
        print(f"    {response}")
    for event in processor.kitchen_events:
        print(f"  kitchen: {event}")
    print("  accepted order numbers: " + ", ".join(processor.kitchen.accepted))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dedupe", action="store_true",
        help="have kitchen accept each original order number only once",
    )
    args = parser.parse_args()
    mode = "on" if args.dedupe else "off"
    show(f"Default batch retry (kitchen dedupe {mode})", *simulate(False, args.dedupe))
    print()
    show(f"Partial batch response (kitchen dedupe {mode})", *simulate(True, args.dedupe))


if __name__ == "__main__":
    main()
