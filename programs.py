#!/usr/bin/env python3
"""
Workload catalogue used by the Workloads page and run_extra.py.

Small inputs run completely. Inputs too large for that use a WINDOW of the real
loops (never a skipping stride):
  * matmul: 2 rows of i, 32 consecutive middle-loop iterations, FULL inner loop.
  * BFS:    the first 64 vertices that a real BFS dequeues.
Every trace says in its note whether it is complete or a window.
"""
import random
from array import array
from collections import deque
from functools import lru_cache

try:
    from workloads import trace_gen as tg
except ImportError:                       # run from inside workloads/
    import trace_gen as tg

from cache_sim import Cache

MATRIX_FULL_LIMIT = 128
WINDOW_ROWS, WINDOW_MIDDLE, BFS_WINDOW = 2, 32, 64

# BFS address map: the matrix comes last, so it can never overlap anything else.
OFFSETS, EDGES, QUEUE, VISITED, MATRIX = (0x1000_0000, 0x2000_0000, 0x3000_0000,
                                          0x4000_0000, 0x1_0000_0000)


# ---------------- matrix multiplication -----------------------------------
def matmul_window(n, order, rows=WINDOW_ROWS, middle=WINDOW_MIDDLE):
    """Same loops and addresses as trace_gen.matmul_*, restricted to a window."""
    tr = tg.Tracer()
    # spread the three matrices far enough apart for this N (up to 256 MiB each)
    size = n * n * 4
    if size <= tg.REGION:
        A, B, C = tg.BASE1, tg.BASE2, tg.BASE3
    elif size <= 1 << 28:
        A, B, C = 0x1000_0000, 0x2000_0000, 0x3000_0000
    else:
        raise ValueError("matrix too large")
    step = max(1, n // rows)
    for i in range(0, n, step)[:rows]:
        for m in range(min(middle, n)):
            if order == "ijk":
                j = m
                for k in range(n):
                    tr.read(A + (i * n + k) * 4)
                    tr.read(B + (k * n + j) * 4)
                tr.write(C + (i * n + j) * 4)
            else:
                k = m
                tr.read(A + (i * n + k) * 4)
                for j in range(n):
                    tr.read(B + (k * n + j) * 4)
                    tr.read(C + (i * n + j) * 4)
                    tr.write(C + (i * n + j) * 4)
    return tr


def _matmul(order, n):
    if n <= MATRIX_FULL_LIMIT:
        A, B = tg.make_matrices(n)
        fn = tg.matmul_ijk if order == "ijk" else tg.matmul_ikj
        return fn(n, A, B)[0], "complete run"
    tr = matmul_window(n, order)
    return tr, (f"window: {WINDOW_ROWS} rows of i, {WINDOW_MIDDLE} consecutive "
                f"{'j' if order == 'ijk' else 'k'} iterations, full inner loop")


# ---------------- graph traversal (BFS) ------------------------------------
def make_graph(v, extra_degree=3, seed=5):
    """Connected undirected random graph: a random spanning tree plus extra edges."""
    rnd = random.Random(seed)
    adj = [set() for _ in range(v)]

    def link(a, b):
        if a != b:
            adj[a].add(b)
            adj[b].add(a)

    for u in range(1, v):
        link(u, rnd.randrange(u))
    for _ in range(v * extra_degree // 2):
        link(rnd.randrange(v), rnd.randrange(v))
    return [sorted(s) for s in adj]


def bfs(adj, representation, max_vertices=None):
    """A real breadth-first search. Returns (trace, visit order)."""
    v = len(adj)
    tr = tg.Tracer()
    start = [0]
    for nb in adj:
        start.append(start[-1] + len(nb))
    visited = bytearray(v)
    visited[0] = 1
    tr.write(VISITED)
    queue = deque([0])
    tr.write(QUEUE)
    head, tail, order = 0, 1, []

    def discover(w):
        nonlocal tail
        tr.read(VISITED + w)
        if not visited[w]:
            visited[w] = 1
            tr.write(VISITED + w)
            tr.write(QUEUE + tail * 4)
            tail += 1
            queue.append(w)

    while queue and (max_vertices is None or len(order) < max_vertices):
        u = queue.popleft()
        tr.read(QUEUE + head * 4)
        head += 1
        order.append(u)
        if representation == "matrix":
            row, neighbours = MATRIX + u * v * 4, set(adj[u])
            for w in range(v):
                tr.read(row + w * 4)
                if w in neighbours:
                    discover(w)
        else:
            tr.read(OFFSETS + u * 4)
            tr.read(OFFSETS + (u + 1) * 4)
            for e, w in enumerate(adj[u], start[u]):
                tr.read(EDGES + e * 4)
                discover(w)
    return tr, order


@lru_cache(maxsize=3)
def _graph(v):
    return make_graph(v)


def _bfs(representation, v):
    limit = None if v <= 1000 else BFS_WINDOW
    tr, _ = bfs(_graph(v), representation, limit)
    note = ("complete traversal" if limit is None else
            f"window: first {BFS_WINDOW} vertices dequeued by the real BFS")
    return tr, note


# ---------------- the other workloads (complete runs) ----------------------
def _array(n):
    return tg.traverse_array(n, 4)[0], "complete run, 4 passes"


def _list(layout, n):
    return tg.traverse_list(n, 4, layout)[0], "complete run, 4 passes"


def _search(kind, n):
    data, queries = tg.make_search_data(n, tg.SEARCH_QUERIES)
    fn = tg.linear_search if kind == "linear" else tg.binary_search
    return fn(data, queries)[0], f"complete run, {tg.SEARCH_QUERIES} queries"


CATALOGUE = {
    "matmul": {"label": "Matrix multiplication", "sizes": [32, 64, 2560, 5120], "size_name": "N",
               "variants": {"ijk": "ijk loop order", "ikj": "ikj loop order"},
               "pair": ["ijk", "ikj"]},
    "traversal": {"label": "Array vs linked list", "sizes": [4096, 10000, 16384, 50000], "size_name": "n",
                  "variants": {"array": "Array", "list-random": "Linked list (scattered)",
                               "list-sequential": "Linked list (in order)"},
                  "pair": ["array", "list-random"]},
    "search": {"label": "Linear vs binary search", "sizes": [2000, 8000, 10000, 50000], "size_name": "n",
               "variants": {"linear": "Linear search", "binary": "Binary search"},
               "pair": ["linear", "binary"]},
    "bfs": {"label": "Graph traversal (BFS)", "sizes": [1000, 10000, 50000], "size_name": "V",
            "variants": {"matrix": "Adjacency matrix", "list": "Adjacency list"},
            "pair": ["matrix", "list"]},
}


@lru_cache(maxsize=4)
def build(workload, variant, size):
    """Return (Tracer, note). Only catalogue entries are accepted."""
    info = CATALOGUE.get(workload)
    if not info or variant not in info["variants"] or size not in info["sizes"]:
        raise ValueError("unknown workload, variant or size")
    if workload == "matmul":
        return _matmul(variant, size)
    if workload == "bfs":
        return _bfs(variant, size)
    if workload == "search":
        return _search(variant, size)
    return _array(size) if variant == "array" else _list(variant.split("-")[1], size)


# ---------------- exact speed-up ------------------------------------------
@lru_cache(maxsize=4)
def _compressed(workload, variant, size):
    """Drop an access when it falls in the same 16-byte block as the one before.
    It is a certain hit for every block size >= 16 B and changes no cache state."""
    addr = build(workload, variant, size)[0].addr
    kept, last = array("Q"), -1
    for a in addr:
        if a >> 4 != last:
            last = a >> 4
            kept.append(a)
    return kept, len(addr) - len(kept)


def measure(workload, variant, size, capacity, block, assoc, policy):
    if block < 16:
        raise ValueError("block size must be at least 16 bytes here")
    cache = Cache(capacity, block, assoc, policy)
    kept, certain_hits = _compressed(workload, variant, size)
    cache.run(kept)
    cache.accesses += certain_hits
    cache.hits += certain_hits
    return dict(cache.stats(), num_sets=cache.num_sets, assoc=cache.assoc, policy=cache.policy,
                offset_bits=cache.offset_bits, index_bits=cache.index_bits)
