"""Illustrative event order only. No network or database connections."""
import sys

def pause(question):
    print(question)
    if sys.stdin.isatty():
        input("Press Enter to reveal... ")

def main():
    primary = {41}
    standby = primary.copy()
    reader = primary.copy()
    snapshot = None

    print("Checkout commits order 42. The separate report replica is behind.")
    primary.add(42)
    standby.add(42)
    pause("Will a report on the replica include order 42 yet?")
    print("Confirmation on primary:", sorted(primary))
    print("Report on replica:", sorted(reader))
    print("Single standby accepts client reads? No.")
    assert 42 in primary and 42 not in reader

    pause("Zone A fails. Which orders are on the promoted standby?")
    primary = standby
    print("After reconnecting to the new primary:", sorted(primary))
    assert 42 in primary

    reader = primary.copy()
    print("Report after catch-up:", sorted(reader))
    snapshot = primary.copy()
    primary.remove(42)
    reader = primary.copy()
    pause("A delete has replicated. Where can you find the original order?")
    print("Current primary:", sorted(primary), "Replica:", sorted(reader))
    print("Separate restore from before deletion:", sorted(snapshot))
    assert 42 in snapshot and 42 not in reader and 42 not in primary

if __name__ == "__main__":
    main()
