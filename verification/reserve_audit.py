"""Verify reserve sizing on the 20 archived full-fill, 1,024-pool terminal states."""
import argparse
import csv
import hashlib
import json
from collections import defaultdict, deque
from pathlib import Path


def terminal_state(path, seed):
    raw = path.read_bytes()
    lines = iter(raw.decode("utf-8-sig").splitlines())
    if next(lines) != "RECOVERY_WORKLOAD_V1":
        raise ValueError(f"Unknown format in {path}")
    k, q, b, steps = map(int, next(lines).split())
    if (q, b, steps) != (16, 1024, 50):
        raise ValueError(f"Unexpected experiment dimensions in {path}")
    pools = [list(map(int, next(lines).split())) for _ in range(b)]
    demands = [list(map(int, next(lines).split())) for _ in range(q)]
    if any(len(d) != k for d in demands):
        raise ValueError("Wrong demand dimension")
    for _ in range(steps):
        event, index, unused, capacity, mask = map(int, next(lines).split())
        if (event, unused, mask) != (0, 0, 0) or not (0 <= index < b and capacity >= 0):
            raise ValueError("Expected a single-pool capacity assignment")
        pools[index][1] = capacity
    if any(line.strip() for line in lines):
        raise ValueError("Unexpected trailing records")
    supply = defaultdict(lambda: [0] * q)
    existing = set()
    for mask, capacity, owner in pools:
        if not (0 <= owner < q and 0 <= mask < 1 << k and capacity >= 0):
            raise ValueError("Invalid pool record")
        supply[mask][owner] += capacity
        existing.add((mask, owner))
    return {"seed":seed, "file":path.name, "sha256":hashlib.sha256(raw).hexdigest(),
            "demand":demands,
            "supply":[[m, supply[m]] for m in sorted(supply)],
            "locations":sorted([m,o] for m,o in existing if m)}


def hall_values(demand, supply):
    values = []
    for group in range(1 << len(demand)):
        needed = sum(d for i,d in enumerate(demand) if group & (1 << i))
        adjacent = sum(cap for mask,cap in supply.items() if mask & group)
        values.append(needed-adjacent)
    return values


def flow_deficit(demand, supply, extra_mask=0, extra_slots=0):
    """Fresh max flow on the type-to-signature assignment graph."""
    capacities = dict(supply)
    if extra_slots:
        capacities[extra_mask] = capacities.get(extra_mask, 0) + extra_slots
    source, sink = ("s",), ("t",)
    residual = defaultdict(dict)
    def arc(u, v, c):
        residual[u][v] = c
        residual[v][u] = 0
    total = sum(demand)
    for i, count in enumerate(demand):
        arc(source, ("type",i), count)
    for mask, cap in capacities.items():
        if not mask or not cap:
            continue
        node = ("pool",mask)
        arc(node, sink, cap)
        for i in range(len(demand)):
            if mask & (1 << i):
                arc(("type",i), node, total)
    matched = 0
    while matched < total:
        previous = {source:None}
        queue = deque([source])
        while queue and sink not in previous:
            u = queue.popleft()
            for v,room in residual[u].items():
                if room > 0 and v not in previous:
                    previous[v] = u
                    queue.append(v)
        if sink not in previous:
            break
        amount, node = total-matched, sink
        while node != source:
            u = previous[node]
            amount = min(amount,residual[u][node])
            node = u
        node = sink
        while node != source:
            u = previous[node]
            residual[u][node] -= amount
            residual[node][u] += amount
            node = u
        matched += amount
    return total-matched


def audit(state):
    masks = [mask for mask,_ in state["supply"] if mask]
    before, floors = [], {mask:[] for mask in masks}
    checks = 0
    snapshots = []
    for scenario,demand in enumerate(state["demand"]):
        supply = {m:sum(owners)-owners[scenario] for m,owners in state["supply"]}
        values = hall_values(demand, supply)
        initial = max(values)
        if flow_deficit(demand, supply) != initial:
            raise AssertionError((state["seed"],scenario,"baseline"))
        before.append(initial)
        snapshots.append((supply,demand))
        checks += 1
        for mask in masks:
            floor = max(v for j,v in enumerate(values) if j & mask == 0)
            floors[mask].append(floor)
            for slots in sorted({initial//2,max(0,initial-1),initial} - {0}):
                expected = max(floor, initial-slots)
                if flow_deficit(demand, supply, mask, slots) != expected:
                    raise AssertionError((state["seed"],scenario,mask,slots))
                checks += 1
    external = {m for m in masks if max(floors[m]) == 0}
    eligible_sites = sum(m in external and before[o] == 0 for m,o in state["locations"])
    # Evaluate the proposed common budget and its predecessor by fresh flow.
    # Site classes sharing an eligibility mask reuse the same survivor solve.
    budget = max(before)
    for extra in sorted({budget, max(0,budget-1)}):
        actual = {}
        for m in masks:
            actual[m] = [flow_deficit(demand,supply,m,extra) for supply,demand in snapshots]
            checks += len(snapshots)
        external_at_extra = {m for m in masks if max(actual[m]) == 0}
        local_at_extra = sum(all((before[s] if s == o else d) == 0
                                 for s,d in enumerate(actual[m]))
                             for m,o in state["locations"])
        if external_at_extra != (external if extra == budget else set()):
            raise AssertionError((state["seed"],extra,"external"))
        if local_at_extra != (eligible_sites if extra == budget else 0):
            raise AssertionError((state["seed"],extra,"local"))
    return {"seed":state["seed"], "scenarios":len(before),
            "deficient_scenarios":sum(d>0 for d in before),"worst_initial":max(before),
            "external_masks":len(masks),"external_masks_curing_all":len(external),
            "local_mask_owner_pairs":len(state["locations"]),
            "local_pairs_curing_all":eligible_sites,
            "fresh_flow_checks":checks}


def main():
    folder = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workloads", type=Path, help="Original observed_round0/workloads folder")
    parser.add_argument("--states", type=Path, default=folder/"reserve_states.json")
    parser.add_argument("--csv", type=Path, help="Write per-seed results to this path")
    args = parser.parse_args()
    if args.workloads:
        states = [terminal_state(args.workloads/f"observed_p1024_fill100_{i}.txt", i)
                  for i in range(20)]
        if args.states.exists():
            if json.loads(args.states.read_text(encoding="utf8")) != states:
                raise ValueError("Reconstructed states differ from the supplied states")
        else:
            args.states.write_text(json.dumps(states, separators=(",",":"))+"\n",encoding="utf8")
    else:
        states = json.loads(args.states.read_text(encoding="utf8"))
    if [s["seed"] for s in states] != list(range(20)):
        raise ValueError("Expected seeds 0 through 19")
    results = [audit(s) for s in states]
    if args.csv:
        with args.csv.open("w",newline="",encoding="utf8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(results[0]))
            writer.writeheader()
            writer.writerows(results)
    else:
        with (folder/"reserve_results.csv").open(encoding="utf8",newline="") as stream:
            saved = [{k:int(v) for k,v in row.items()} for row in csv.DictReader(stream)]
        if saved != results:
            raise AssertionError("Per-seed results differ from reserve_results.csv")
    for col in list(results[0])[1:]:
        print(col, sum(row[col] for row in results), "over 20 workloads")
    print("Worst-deficit range:", min(r["worst_initial"] for r in results),
          max(r["worst_initial"] for r in results))


if __name__ == "__main__":
    main()
