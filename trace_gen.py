#!/usr/bin/env python3
"""
Workload programs + memory-access trace generation.

Every workload below is a REAL program: it actually performs its computation
(multiplies matrices, walks lists, searches arrays) and verifies its result.
Each time the program reads/writes a data element it calls
Tracer.read()/write() with the element's *simulated* byte address:

    address = base_address_of_structure + offset_of_element

Simulated address space (separate, non-overlapping ranges, byte addressed):
    0x0010_0000  structure 1 (matrix A / array / linked-list pool / sorted array)
    0x0020_0000  structure 2 (matrix B)
    0x0030_0000  structure 3 (matrix C)

Element sizes: int = 4 bytes; linked-list node = 16 bytes
(value: int @ +0, next-pointer: 8 bytes @ +8, 4 bytes padding).

Trace file format (one access per line):  "R 0x100004"  or  "W 0x300010"
"""
import csv
import os
import random
import sys
from array import array

BASE1, BASE2, BASE3 = 0x100000, 0x200000, 0x300000
INT = 4
NODE = 16
REGION = BASE2 - BASE1                    # bytes available to each structure


class Tracer:
    """Compact trace: addresses in an array, one flag byte per access (1 = write),
    so traces with millions of accesses still fit in memory."""
    def __init__(self):
        self.addr = array("Q")
        self.wr = bytearray()

    def read(self, addr):
        self.addr.append(addr)
        self.wr.append(0)

    def write(self, addr):
        self.addr.append(addr)
        self.wr.append(1)

    def lines(self, limit=None):
        """Yield 'R 0x...' / 'W 0x...' text lines."""
        for a, w in zip(self.addr[:limit], self.wr[:limit]):
            yield f"{'W' if w else 'R'} {a:#x}\n"

    def save(self, path):
        with open(path, "w") as f:
            f.writelines(self.lines())

    def __len__(self):
        return len(self.addr)


# ----------------------------------------------------------------------
# Workload 1 (Category A): matrix multiplication, loop orders ijk and ikj
# ----------------------------------------------------------------------
def make_matrices(n, seed=1):
    if n * n * INT > REGION:
        raise ValueError(f"N={n}: each matrix needs {n * n * INT} bytes and would "
                         f"overlap the next one (limit {REGION} bytes)")
    rnd = random.Random(seed)             # same input data for both loop orders
    A = [[rnd.randint(0, 9) for _ in range(n)] for _ in range(n)]
    B = [[rnd.randint(0, 9) for _ in range(n)] for _ in range(n)]
    return A, B


def matmul_ijk(n, A, B):
    tr, C = Tracer(), [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            total = 0                                      # kept in a register
            for k in range(n):
                tr.read(BASE1 + (i * n + k) * INT)         # A[i][k]  (row walk)
                tr.read(BASE2 + (k * n + j) * INT)         # B[k][j]  (column walk)
                total += A[i][k] * B[k][j]
            tr.write(BASE3 + (i * n + j) * INT)            # C[i][j]
            C[i][j] = total
    return tr, C


def matmul_ikj(n, A, B):
    tr, C = Tracer(), [[0] * n for _ in range(n)]
    for i in range(n):
        for k in range(n):
            tr.read(BASE1 + (i * n + k) * INT)             # A[i][k]  (reused n times)
            a = A[i][k]
            for j in range(n):
                tr.read(BASE2 + (k * n + j) * INT)         # B[k][j]  (row walk)
                tr.read(BASE3 + (i * n + j) * INT)         # C[i][j]  (read)
                tr.write(BASE3 + (i * n + j) * INT)        # C[i][j]  (write)
                C[i][j] += a * B[k][j]
    return tr, C


# ----------------------------------------------------------------------
# Workload 2 (Category B): array vs linked-list traversal
# ----------------------------------------------------------------------
class Node:
    __slots__ = ("value", "next", "addr")


def build_list(n, layout, seed=7):
    """layout='random': nodes scattered over a pool of n slots (realistic heap);
       layout='sequential': node i sits in slot i (best case for a list)."""
    slots = list(range(n))
    if layout == "random":
        random.Random(seed).shuffle(slots)
    nodes = []
    for i in range(n):
        nd = Node()
        nd.value, nd.addr, nd.next = i, BASE1 + slots[i] * NODE, None
        nodes.append(nd)
    for a, b in zip(nodes, nodes[1:]):
        a.next = b
    return nodes[0]


def traverse_array(n, passes):
    tr, arr, s = Tracer(), list(range(n)), 0
    for _ in range(passes):
        for i in range(n):
            tr.read(BASE1 + i * INT)
            s += arr[i]
    return tr, s


def traverse_list(n, passes, layout):
    head, tr, s = build_list(n, layout), Tracer(), 0
    for _ in range(passes):
        node = head
        while node is not None:
            tr.read(node.addr)              # node.value  (offset 0)
            s += node.value
            tr.read(node.addr + 8)          # node.next   (offset 8)
            node = node.next
    return tr, s


# ----------------------------------------------------------------------
# Workload 3 (Category B): linear search vs binary search (same data/queries)
# ----------------------------------------------------------------------
def make_search_data(n, nq, seed=3):
    data = [2 * i for i in range(n)]                       # sorted, distinct
    rnd = random.Random(seed)
    queries = [rnd.choice(data) for _ in range(nq)]        # all present
    return data, queries


def linear_search(data, queries):
    tr, found = Tracer(), 0
    for q in queries:
        for i in range(len(data)):
            tr.read(BASE1 + i * INT)
            if data[i] == q:
                found += 1
                break
    return tr, found


def binary_search(data, queries):
    tr, found = Tracer(), 0
    for q in queries:
        lo, hi = 0, len(data) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            tr.read(BASE1 + mid * INT)
            if data[mid] == q:
                found += 1
                break
            if data[mid] < q:
                lo = mid + 1
            else:
                hi = mid - 1
    return tr, found


# ----------------------------------------------------------------------
# Driver
# ----------------------------------------------------------------------
MATRIX_SIZES = (32, 64)
LIST_SIZES, LIST_PASSES = (4096, 16384), 4
SEARCH_SIZES, SEARCH_QUERIES = (2000, 8000), 200


def generate_all(outdir="traces"):
    os.makedirs(outdir, exist_ok=True)
    meta = []

    def emit(workload, variant, param, tr, extra):
        name = f"{workload}_{variant}_{param}"
        tr.save(os.path.join(outdir, name + ".trace"))
        os.makedirs("samples", exist_ok=True)          # first 40 accesses, for the report
        with open(os.path.join("samples", name + "_sample.txt"), "w") as f:
            f.writelines(tr.lines(40))
        reads = len(tr) - sum(tr.wr)
        meta.append(dict(trace=name, workload=workload, variant=variant,
                         input_size=param, trace_length=len(tr),
                         reads=reads, writes=len(tr) - reads, parameters=extra))
        print(f"{name:28s} {len(tr):>9,d} accesses")

    for n in MATRIX_SIZES:
        A, B = make_matrices(n)
        t1, C1 = matmul_ijk(n, A, B)
        t2, C2 = matmul_ikj(n, A, B)
        assert C1 == C2, "loop orders must give identical results"
        ref = [[sum(A[i][k] * B[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
        assert C1 == ref
        extra = f"N={n}, int=4B, row-major, seed=1"
        emit("matmul", "ijk", f"n{n}", t1, extra)
        emit("matmul", "ikj", f"n{n}", t2, extra)

    for n in LIST_SIZES:
        extra = f"n={n}, passes={LIST_PASSES}"
        t, s = traverse_array(n, LIST_PASSES)
        assert s == LIST_PASSES * n * (n - 1) // 2
        emit("traversal", "array", f"n{n}", t, extra + ", elem=4B")
        for layout in ("random", "sequential"):
            t, s2 = traverse_list(n, LIST_PASSES, layout)
            assert s2 == s, "list and array must compute the same sum"
            emit("traversal", f"list-{layout}", f"n{n}", t, extra + ", node=16B, layout seed=7")

    for n in SEARCH_SIZES:
        data, qs = make_search_data(n, SEARCH_QUERIES)
        extra = f"n={n}, queries={SEARCH_QUERIES}, elem=4B, seed=3"
        t1, f1 = linear_search(data, qs)
        t2, f2 = binary_search(data, qs)
        assert f1 == f2 == SEARCH_QUERIES
        emit("search", "linear", f"n{n}", t1, extra)
        emit("search", "binary", f"n{n}", t2, extra)

    with open(os.path.join(outdir, "trace_metadata.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(meta[0]))
        w.writeheader()
        w.writerows(meta)
    print("metadata ->", os.path.join(outdir, "trace_metadata.csv"))


if __name__ == "__main__":
    generate_all(sys.argv[1] if len(sys.argv) > 1 else "traces")
