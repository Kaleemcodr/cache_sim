"""Unit tests with hand-computed expectations. Run: python test_cache.py"""
from cache_sim import Cache, simulate

def run(addrs, **kw):
    c = Cache(**kw); [c.access(a) for a in addrs]; return c

# 1. Direct-mapped, 4 blocks x 16B (64B). 0x00 and 0x40 collide on index 0.
c = run([0x00, 0x40, 0x00, 0x40], capacity=64, block_size=16, assoc=1)
assert (c.hits, c.misses) == (0, 4), "conflict misses in direct-mapped"

# 2. Same pattern with 2-way: both blocks fit in set 0 -> 2 misses, 2 hits.
c = run([0x00, 0x40, 0x00, 0x40], capacity=64, block_size=16, assoc=2, policy="LRU")
assert (c.hits, c.misses) == (2, 2)

# 3. Spatial locality: 16 sequential ints, 16B blocks -> 4 misses, 12 hits.
c = run([4 * i for i in range(16)], capacity=64, block_size=16, assoc=1)
assert (c.hits, c.misses) == (12, 4)

# 4. LRU vs FIFO. Fully associative, 2 blocks. Sequence A B A C A:
#    LRU: A m, B m, A h, C m (evict B), A h  -> 2 hits
#    FIFO: A m, B m, A h, C m (evict A), A m -> 1 hit
seq = [0x00, 0x10, 0x00, 0x20, 0x00]
c = run(seq, capacity=32, block_size=16, assoc=0, policy="LRU");  assert c.hits == 2
c = run(seq, capacity=32, block_size=16, assoc=0, policy="FIFO"); assert c.hits == 1

# 5. Address decomposition: 1KB, 32B blocks, 2-way -> 16 sets, 5 offset, 4 index bits
c = Cache(1024, 32, 2)
assert (c.num_sets, c.offset_bits, c.index_bits) == (16, 5, 4)

# 6. Fully associative: no index bits.
c = Cache(1024, 32, 0); assert (c.num_sets, c.assoc, c.index_bits) == (1, 32, 0)

# 7. Random is reproducible with a fixed seed and counts add up.
import random
rnd = random.Random(5); t = [rnd.randrange(0, 8192) for _ in range(5000)]
a = simulate(t, 512, 16, 4, "RANDOM", seed=1); b = simulate(t, 512, 16, 4, "RANDOM", seed=1)
assert a.hits == b.hits and a.hits + a.misses == a.accesses == 5000

# 8. Batch run() equals one-by-one access() for every policy/associativity.
for assoc in (1, 2, 4, 8, 0):
    for pol in ("LRU", "FIFO", "RANDOM"):
        x = Cache(512, 16, assoc, pol, seed=3); [x.access(v) for v in t]
        y = simulate(t, 512, 16, assoc, pol, seed=3)
        assert (x.hits, x.misses) == (y.hits, y.misses), (assoc, pol)
# 9. Invalid set-ups are rejected instead of being simulated wrongly.
for bad in [(1024, 32, -2), (1024, 32, 3), (1024, 32, 64), (768, 32, 1),
            (1024, 24, 1), (16, 32, 1)]:
    try:
        Cache(*bad)
    except ValueError:
        continue
    raise AssertionError(f"accepted invalid configuration {bad}")

# 10. Trace parsing: 0x means hex, anything else is decimal.
import os, tempfile
from cache_sim import load_trace
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "t.trace")
    with open(path, "w") as f:
        f.write("# comment\n100, 255\nR 0x100\nW 64  # note\n")
    assert load_trace(path) == [100, 255, 256, 64]
    for text in ("1A\n", "-4\n", "hello\n"):
        with open(path, "w") as f:
            f.write(text)
        try:
            load_trace(path)
        except ValueError:
            continue
        raise AssertionError(f"accepted bad trace line {text!r}")
print("All tests passed.")


# ---------------------------------------------------------------------
# Independent cross-check: a second, deliberately different implementation
# (explicit lines with timestamps, no OrderedDict) must give identical
# hit/miss results for direct-mapped, LRU, FIFO and seeded Random.
# ---------------------------------------------------------------------
import random as _r

def reference_sim(addrs, capacity, block, assoc, policy):
    nblocks = capacity // block
    ways = nblocks if assoc == 0 else min(assoc, nblocks)   # can't have more ways than blocks
    nsets = nblocks // ways
    sets = [[] for _ in range(nsets)]          # each line: [tag, last_used, inserted]
    hits = 0
    rnd = _r.Random(42)                        # same seed as Cache's default
    for t, a in enumerate(addrs):
        blk = a // block                       # plain arithmetic instead of shifts
        idx, tag = blk % nsets, blk // nsets
        line = next((l for l in sets[idx] if l[0] == tag), None)
        if line:
            hits += 1
            line[1] = t
        else:
            if len(sets[idx]) == ways:
                if policy == "RANDOM" and ways > 1:
                    # lines are stored in arrival order, like the simulator's sets
                    del sets[idx][rnd.randrange(len(sets[idx]))]
                else:
                    key = 2 if (policy == "FIFO" or ways == 1) else 1
                    sets[idx].remove(min(sets[idx], key=lambda l: l[key]))
            sets[idx].append([tag, t, t])
    return hits, len(addrs) - hits

rng = _r.Random(2024)
checked = 0
for trial in range(300):
    cap = rng.choice([64, 128, 256, 512, 1024, 4096])
    blk = rng.choice([4, 8, 16, 32, 64])
    if cap // blk < 1:
        continue
    assoc = rng.choice([a for a in (1, 2, 4, 8, 0) if a <= cap // blk])
    pol = rng.choice(["LRU", "FIFO", "RANDOM"])
    span = rng.choice([256, 2048, 65536])
    trace = [rng.randrange(0, span) & ~3 for _ in range(rng.choice([50, 400, 2000]))]
    # sprinkle repeats so hits actually happen
    trace += rng.sample(trace, len(trace) // 2)
    exp = reference_sim(trace, cap, blk, assoc, pol)
    c = simulate(trace, cap, blk, assoc, pol)
    assert (c.hits, c.misses) == exp, (cap, blk, assoc, pol, (c.hits, c.misses), exp)
    checked += 1
print(f"Cross-check vs independent reference: {checked} random configurations identical.")


# ---------------------------------------------------------------------
# Workload catalogue: BFS, matrix window and the compressed simulation.
# ---------------------------------------------------------------------
from workloads import programs as P

graph = P.make_graph(300)
(_, order_m), (_, order_l) = P.bfs(graph, "matrix"), P.bfs(graph, "list")
assert order_m == order_l and sorted(order_l) == list(range(300)), "BFS must visit every vertex once"

A, B = P.tg.make_matrices(16)
for order, fn in (("ijk", P.tg.matmul_ijk), ("ikj", P.tg.matmul_ikj)):
    assert P.matmul_window(16, order, rows=16, middle=16).addr == fn(16, A, B)[0].addr

# Skipping same-16B-block repeats must give exactly the same counts.
for args in [("matmul", "ijk", 32), ("traversal", "list-random", 4096), ("bfs", "list", 1000)]:
    full = P.build(*args)[0].addr
    for cfg in [(1024, 16, 1, "LRU"), (4096, 32, 4, "FIFO"), (2048, 64, 0, "RANDOM")]:
        a, b = simulate(full, *cfg), P.measure(*args, *cfg)
        assert (a.hits, a.misses) == (b["hits"], b["misses"]), (args, cfg)
print("Workload tests passed.")
