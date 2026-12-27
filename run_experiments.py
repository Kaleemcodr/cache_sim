#!/usr/bin/env python3
"""
Run every trace against a sweep of cache configurations; save raw CSV.

  python run_experiments.py                    # all workloads
  python run_experiments.py --workload matmul  # one workload (matmul|traversal|search)
Output: results/results_<workload>.csv  and merged results/all_results.csv
"""
import argparse
import csv
import glob
import os
import time

from cache_sim import Cache, load_trace

CAPACITIES = [1024, 2048, 4096, 8192]        # bytes
BLOCKS = [16, 32, 64, 128]                   # bytes
ASSOCS = [1, 2, 4, 8, 0]                     # 1 = direct-mapped, 0 = fully associative
POLICIES = ["LRU", "FIFO", "RANDOM"]
SEED = 42
FIELDS = ["trace", "workload", "variant", "input_size", "trace_length",
          "capacity_B", "block_B", "associativity", "policy",
          "accesses", "hits", "misses", "hit_rate", "miss_rate"]


def assoc_label(a):
    return "direct" if a == 1 else "full" if a == 0 else f"{a}-way"


def configs():
    for cap in CAPACITIES:
        for blk in BLOCKS:
            for a in ASSOCS:
                for pol in (["LRU"] if a == 1 else POLICIES):   # policy N/A for direct-mapped
                    yield cap, blk, a, pol


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workload", default="all")
    ap.add_argument("--traces", default="traces")
    ap.add_argument("--out", default="results")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    meta = {r["trace"]: r for r in csv.DictReader(open(f"{args.traces}/trace_metadata.csv"))}
    wl = sorted({m["workload"] for m in meta.values()}) if args.workload == "all" else [args.workload]

    for w in wl:
        rows, t0 = [], time.time()
        for name, m in sorted(meta.items()):
            if m["workload"] != w:
                continue
            addrs = load_trace(f"{args.traces}/{name}.trace")
            for cap, blk, a, pol in configs():
                c = Cache(cap, blk, a, pol, SEED).run(addrs)
                s = c.stats()
                rows.append(dict(trace=name, workload=w, variant=m["variant"],
                                 input_size=m["input_size"], trace_length=m["trace_length"],
                                 capacity_B=cap, block_B=blk, associativity=assoc_label(a),
                                 policy="none" if a == 1 else pol,
                                 accesses=s["accesses"], hits=s["hits"], misses=s["misses"],
                                 hit_rate=round(s["hit_rate"], 6), miss_rate=round(s["miss_rate"], 6)))
        with open(f"{args.out}/results_{w}.csv", "w", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=FIELDS)
            wr.writeheader()
            wr.writerows(rows)
        print(f"{w}: {len(rows)} runs in {time.time()-t0:.0f}s")

    # merge whatever per-workload files exist
    with open(f"{args.out}/all_results.csv", "w", newline="") as out:
        wr = csv.DictWriter(out, fieldnames=FIELDS)
        wr.writeheader()
        for fn in sorted(glob.glob(f"{args.out}/results_*.csv")):
            wr.writerows(csv.DictReader(open(fn)))
    print("merged ->", f"{args.out}/all_results.csv")


if __name__ == "__main__":
    main()
