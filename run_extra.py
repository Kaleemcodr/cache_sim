#!/usr/bin/env python3
"""Extra experiments: the four workload pairs at large sizes (32 KB, 32 B, 4-way,
LRU), and a check of how close the matrix window is to the complete run."""
import csv

from cache_sim import simulate
from workloads import programs as P

PAIRS = [("matmul", 2560), ("matmul", 5120), ("traversal", 10000), ("traversal", 50000),
         ("search", 10000), ("search", 50000), ("bfs", 1000), ("bfs", 10000), ("bfs", 50000)]


def write(name, rows):
    with open(f"results/{name}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerows(rows)


rows = [["workload", "variant", "size", "accesses", "misses", "hit_rate"]]
for wl, size in PAIRS:
    for v in P.CATALOGUE[wl]["pair"]:
        s = P.measure(wl, v, size, 32768, 32, 4, "LRU")
        rows.append([wl, v, size, s["accesses"], s["misses"], f"{s['hit_rate']:.3f}"])
        print(*rows[-1])
write("extra_large", rows)

rows = [["order", "N", "cache_KB", "complete_hit_rate", "window_hit_rate"]]
for order in ("ijk", "ikj"):
    A, B = P.tg.make_matrices(128)
    full = (P.tg.matmul_ijk if order == "ijk" else P.tg.matmul_ikj)(128, A, B)[0].addr
    window = P.matmul_window(128, order).addr
    for kb in (4, 32):
        f, w = (simulate(t, kb * 1024, 32, 4).stats()["hit_rate"] for t in (full, window))
        rows.append([order, 128, kb, f"{f:.3f}", f"{w:.3f}"])
        print(*rows[-1])
write("extra_window_check", rows)
