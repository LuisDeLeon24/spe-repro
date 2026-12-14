#!/usr/bin/env python3
"""Pick a reduced, seeded, difficulty-stratified subset of terminal-bench-core==0.1.1.

Excludes the 5 tasks that ended in test_timeout for BOTH systems at every effort
in the paper (Table 10), since they are unscorable for both and add only cost.
"""
import argparse, json, random, sys
from pathlib import Path
import yaml

PAPER_SHARED_TEST_TIMEOUT = [
    "build-initramfs-qemu", "swe-bench-astropy-1", "swe-bench-astropy-2",
    "swe-bench-fsspec", "swe-bench-langcodes",
]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks-dir", required=True, help="dir from: tb datasets download -d terminal-bench-core==0.1.1")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=20261214)
    ap.add_argument("--out", default="subset.json")
    a = ap.parse_args()
    tasks = {}
    for ty in sorted(Path(a.tasks_dir).glob("*/task.yaml")):
        meta = yaml.safe_load(ty.read_text())
        tasks[ty.parent.name] = {"difficulty": meta.get("difficulty", "unknown"), "category": meta.get("category", "unknown")}
    if len(tasks) != 80:
        print(f"WARNING: expected 80 tasks, found {len(tasks)}", file=sys.stderr)
    pool = {k: v for k, v in tasks.items() if k not in PAPER_SHARED_TEST_TIMEOUT}
    strata = {}
    for k, v in sorted(pool.items()):
        strata.setdefault(v["difficulty"], []).append(k)
    rng = random.Random(a.seed)
    # proportional allocation (largest remainder)
    total = len(pool)
    raw = {d: a.n * len(ks) / total for d, ks in strata.items()}
    alloc = {d: int(x) for d, x in raw.items()}
    for d in sorted(raw, key=lambda d: raw[d] - alloc[d], reverse=True)[: a.n - sum(alloc.values())]:
        alloc[d] += 1
    chosen = []
    for d in sorted(strata):
        ks = strata[d][:]
        rng.shuffle(ks)
        chosen += ks[: alloc[d]]
    chosen.sort()
    out = {
        "dataset": "terminal-bench-core==0.1.1",
        "seed": a.seed, "n": len(chosen), "population": len(tasks),
        "excluded_shared_test_timeout": PAPER_SHARED_TEST_TIMEOUT,
        "allocation": alloc,
        "strata_sizes": {d: len(ks) for d, ks in strata.items()},
        "tasks": [{"task_id": t, **tasks[t]} for t in chosen],
    }
    Path(a.out).write_text(json.dumps(out, indent=2))
    Path(a.out).with_suffix(".txt").write_text("\n".join(chosen) + "\n")
    print(json.dumps({"n": len(chosen), "allocation": alloc, "strata_sizes": out["strata_sizes"]}))

if __name__ == "__main__":
    main()
