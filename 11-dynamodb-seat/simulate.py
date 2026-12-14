#!/usr/bin/env python3
"""Local-only model of competing DynamoDB writes for one concert seat."""

from dataclasses import dataclass


SEAT_KEY = "gig-7#A12"


@dataclass(frozen=True)
class Reservation:
    customer: str
    request_id: str


class LocalTable:
    """Tiny in-memory stand-in; put_if_absent models an atomic conditional PutItem."""

    def __init__(self) -> None:
        self.item: dict[str, str] | None = None

    def get(self) -> dict[str, str] | None:
        return self.item.copy() if self.item else None

    def put_unconditionally(self, reservation: Reservation) -> None:
        self.item = {
            "pk": SEAT_KEY,
            "customer": reservation.customer,
            "request_id": reservation.request_id,
        }

    def put_if_absent(self, reservation: Reservation) -> dict[str, str] | None:
        """Model a successful insert or the old item returned on condition failure."""
        if self.item is not None:
            return self.item.copy()
        self.put_unconditionally(reservation)
        return None


def claim(table: LocalTable, attempt: Reservation) -> str:
    old = table.put_if_absent(attempt)
    if old is None:
        return "booked"
    if (old["pk"], old["customer"], old["request_id"]) == (
        SEAT_KEY, attempt.customer, attempt.request_id
    ):
        return "original confirmation"
    return "seat taken"


def naive_race() -> None:
    table = LocalTable()
    alice = Reservation("Alice", "alice-req-1")
    bob = Reservation("Bob", "bob-req-1")

    # Both reads happen before either write. Both customers see empty seat.
    print("Naive read then PutItem (unconditional)")
    print(f"  Alice reads: {table.get()}")
    print(f"  Bob reads:   {table.get()}")
    table.put_unconditionally(alice)
    print(f"  Alice writes: {table.get()}")
    table.put_unconditionally(bob)
    print(f"  Bob overwrites: {table.get()}")
    print(f"  final owner: {table.get()['customer']}")


def conditional_race() -> None:
    table = LocalTable()
    alice = Reservation("Alice", "alice-req-1")
    bob = Reservation("Bob", "bob-req-1")

    print("\nAtomic conditional PutItem")
    for label, request, expected in [
        ("Alice", alice, "booked"),
        ("Bob", bob, "seat taken"),
        ("Alice, same request", alice, "original confirmation"),
        ("Alice, new request", Reservation("Alice", "alice-req-2"), "seat taken"),
        ("Bob using Alice's reference", Reservation("Bob", alice.request_id), "seat taken"),
    ]:
        result = claim(table, request)
        print(f"  {label}: {result}")
        assert result == expected
    assert table.get()["customer"] == "Alice"
    print(f"  verified owner: {table.get()['customer']}")


def main() -> None:
    naive_race()
    conditional_race()


if __name__ == "__main__":
    main()
