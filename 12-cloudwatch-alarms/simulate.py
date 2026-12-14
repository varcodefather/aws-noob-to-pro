"""Compare two CloudWatch alarm rules locally using complete data."""
from collections import deque

COUNTS = [1, 6, 2, 7, 1, 0]
THRESHOLD = 5


def evaluate(counts, required, periods=3):
    window = deque(maxlen=periods)
    for count in counts:
        window.append(count)
        if len(window) < periods:
            yield "—"
        else:
            breaches = sum(value >= THRESHOLD for value in window)
            yield "ALARM" if breaches >= required else "OK"


def main():
    print("Minute   Errors    3 of 3    2 of 3")
    strict = evaluate(COUNTS, 3)
    flexible = evaluate(COUNTS, 2)
    for minute, (count, left, right) in enumerate(zip(COUNTS, strict, flexible), 1):
        print(f"{minute:>6}   {count:>6}    {left:>6}    {right:>6}")
    print("— = waiting for three complete minutes in this simulation")


if __name__ == "__main__":
    main()
