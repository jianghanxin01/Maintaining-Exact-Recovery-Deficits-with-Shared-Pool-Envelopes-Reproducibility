"""Reproduce the finite checks in the supplement using Python 3.9 or later."""

from fractions import Fraction
from itertools import product


def unmatched(demand, pools):
    """Expand physical slots and maximize matching by augmenting paths."""
    slots = [mask for mask, capacity in pools for _ in range(capacity)]
    occupant = [None] * len(slots)

    def place(kind, visited):
        for slot, mask in enumerate(slots):
            if slot in visited or not (mask & (1 << kind)):
                continue
            visited.add(slot)
            previous = occupant[slot]
            if previous is None or place(previous, visited):
                occupant[slot] = kind
                return True
        return False

    missing = 0
    for kind, count in enumerate(demand):
        for _ in range(count):
            if not place(kind, set()):
                missing += 1
    return missing


def hall_deficits(demand, pools):
    deficits = []
    for subset in range(1 << len(demand)):
        wanted = sum(count for kind, count in enumerate(demand) if subset & (1 << kind))
        available = sum(capacity for mask, capacity in pools if mask & subset)
        deficits.append(wanted - available)
    return deficits


def check_capacity_law():
    checked = 0
    masks = range(8)
    for left, right in product(masks, repeat=2):
        for cap_left, cap_right in product(range(3), repeat=2):
            pools = ((left, cap_left), (right, cap_right))
            for demand in product(range(3), repeat=3):
                deficits = hall_deficits(demand, pools)
                initial = max(deficits)
                for eligible in masks:
                    floor = max(value for subset, value in enumerate(deficits)
                                if subset & eligible == 0)
                    for extra in range(4):
                        predicted = max(floor, initial - extra)
                        actual = unmatched(demand, pools + ((eligible, extra),))
                        if actual != predicted:
                            raise AssertionError((pools, demand, eligible, extra, predicted, actual))
                        checked += 1
    return checked


def check_examples():
    # Domain a loses the A-only pool and domain b loses the B-only pool.
    weights = (Fraction(1, 4), Fraction(3, 4))
    for extra in range(3):
        deficits = (unmatched((2, 1), ((2, 1), (1, extra))),
                    unmatched((1, 1), ((1, 1), (1, extra))))
        probability = sum(p for p, d in zip(weights, deficits) if d > 0)
        expected = sum(p * d for p, d in zip(weights, deficits))
        target = [((2, 1), 1, Fraction(5, 4)),
                  ((1, 1), 1, 1), ((0, 1), Fraction(3, 4), Fraction(3, 4))][extra]
        if (deficits, probability, expected) != target:
            raise AssertionError((extra, deficits, probability, expected))
        print(f"x={extra}: deficits={deficits}, P(shortfall)={probability}, E[shortfall]={expected}")
    # Both types can use X. Only A can use Y. Fixing A on X uses that slot.
    if unmatched((1, 1), ((3, 1), (1, 1))) != 0 or unmatched((0, 1), ((1, 1),)) != 1:
        raise AssertionError("Commitment example failed")


if __name__ == "__main__":
    comparisons = check_capacity_law()
    if comparisons != 497664:
        raise AssertionError(f"Unexpected comparison count: {comparisons}")
    print(f"{comparisons:,} comparisons with maximum physical-slot matching passed.")
    check_examples()
