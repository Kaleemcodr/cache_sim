#!/usr/bin/env python3
"""
Configurable cache simulator (COAL assignment).

Supports: direct-mapped, N-way set-associative, fully associative caches
with LRU / FIFO / Random replacement. Byte addresses, write-allocate
(reads and writes are treated identically for hit/miss counting).

Usage:
  python cache_sim.py --trace traces/matmul_ijk_n32.trace \
        --capacity 2048 --block 32 --assoc 4 --policy LRU
  (--assoc 1 = direct-mapped, --assoc 0 = fully associative)
"""
import argparse
import gzip
import random
from collections import OrderedDict


class Cache:
    def __init__(self, capacity, block_size, assoc, policy="LRU", seed=42):
        """
        capacity   : total cache size in bytes
        block_size : bytes per block (power of two)
        assoc      : ways per set; 1 = direct-mapped, 0 = fully associative
        policy     : 'LRU' | 'FIFO' | 'RANDOM' (ignored for direct-mapped)
        """
        for name, v in (("capacity", capacity), ("block_size", block_size)):
            if v <= 0 or v & (v - 1):
                raise ValueError(f"{name} must be a power of two, got {v}")
        num_blocks = capacity // block_size
        if num_blocks < 1:
            raise ValueError("capacity smaller than one block")
        if assoc == 0:
            assoc = num_blocks                       # fully associative
        if assoc < 0 or assoc & (assoc - 1):
            raise ValueError("associativity must be 0 (fully associative) or a "
                             f"power of two, got {assoc}")
        if assoc > num_blocks:
            raise ValueError(f"associativity {assoc} is larger than the "
                             f"{num_blocks} blocks in the cache")

        self.capacity, self.block_size = capacity, block_size
        self.assoc = assoc
        self.num_sets = num_blocks // assoc
        self.policy = "DIRECT" if assoc == 1 else policy.upper()
        if self.policy not in ("DIRECT", "LRU", "FIFO", "RANDOM"):
            raise ValueError("policy must be LRU, FIFO or RANDOM")

        self.offset_bits = block_size.bit_length() - 1
        self.index_bits = self.num_sets.bit_length() - 1
        self.index_mask = self.num_sets - 1
        self.rng = random.Random(seed)               # fixed seed -> reproducible
        # each set: OrderedDict {tag: None}; order = recency (LRU) or arrival (FIFO)
        self.sets = [OrderedDict() for _ in range(self.num_sets)]
        self.accesses = self.hits = self.misses = 0
        self._last_block = -1

    def access(self, address):
        """Process one byte address. Returns True on hit."""
        self.accesses += 1
        block = address >> self.offset_bits
        # Fast path: same block as previous access is always a hit and
        # cannot change LRU/FIFO/Random state (block is already MRU).
        if block == self._last_block:
            self.hits += 1
            return True
        self._last_block = block
        index = block & self.index_mask
        tag = block >> self.index_bits
        s = self.sets[index]

        if tag in s:
            self.hits += 1
            if self.policy == "LRU":
                s.move_to_end(tag)                   # mark most recently used
            return True

        self.misses += 1
        if len(s) >= self.assoc:                     # set full -> evict
            if self.policy == "RANDOM":
                victim = self.rng.choice(list(s))
                del s[victim]
            else:                                    # LRU / FIFO / DIRECT: oldest first
                s.popitem(last=False)
        s[tag] = None
        return False

    def run(self, addresses):
        """Same logic as access(), but an optimised loop for whole traces."""
        off, ib, mask = self.offset_bits, self.index_bits, self.index_mask
        sets, assoc, pol = self.sets, self.assoc, self.policy
        choice = self.rng.choice
        last = self._last_block
        hits = misses = n = 0
        for address in addresses:
            n += 1
            block = address >> off
            if block == last:
                hits += 1
                continue
            last = block
            s = sets[block & mask]
            tag = block >> ib
            if tag in s:
                hits += 1
                if pol == "LRU":
                    s.move_to_end(tag)
                continue
            misses += 1
            if len(s) >= assoc:
                if pol == "RANDOM":
                    del s[choice(list(s))]
                else:
                    s.popitem(last=False)
            s[tag] = None
        self._last_block = last
        self.accesses += n
        self.hits += hits
        self.misses += misses
        return self

    def stats(self):
        a = self.accesses
        return {
            "accesses": a, "hits": self.hits, "misses": self.misses,
            "hit_rate": self.hits / a if a else 0.0,
            "miss_rate": self.misses / a if a else 0.0,
        }


def parse_address(token):
    """'0x1A' is hexadecimal; a number without the 0x prefix is decimal."""
    value = int(token, 16 if token.lower().startswith("0x") else 10)
    if value < 0:
        raise ValueError("negative address")
    return value


def read_trace(path):
    """Yield integer addresses. Accepts 'R 0x1000', 'W 4096', '0x1000' or
    several addresses per line separated by spaces/commas. '#' starts a comment."""
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as f:
        for line_no, line in enumerate(f, 1):
            for token in line.split("#")[0].replace(",", " ").split():
                if token.upper() in ("R", "W"):
                    continue
                try:
                    yield parse_address(token)
                except ValueError:
                    raise ValueError(
                        f"{path}, line {line_no}: '{token}' is not a valid address "
                        "(write hex with 0x, e.g. 0x1A; other numbers are decimal)"
                    ) from None


def load_trace(path):
    return list(read_trace(path))


def simulate(addresses, capacity, block, assoc, policy="LRU", seed=42):
    c = Cache(capacity, block, assoc, policy, seed)
    c.run(addresses)
    return c


def main():
    p = argparse.ArgumentParser(description="Configurable cache simulator")
    p.add_argument("--trace", required=True)
    p.add_argument("--capacity", type=int, default=2048, help="bytes")
    p.add_argument("--block", type=int, default=32, help="bytes")
    p.add_argument("--assoc", type=int, default=1,
                   help="1=direct-mapped, 2/4/8=set-assoc, 0=fully associative")
    p.add_argument("--policy", default="LRU", choices=["LRU", "FIFO", "RANDOM"])
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args()

    try:
        c = simulate(load_trace(a.trace), a.capacity, a.block, a.assoc, a.policy, a.seed)
    except (ValueError, OSError) as e:
        p.error(str(e))
    s = c.stats()
    org = ("Direct-mapped" if c.assoc == 1 else
           "Fully associative" if c.num_sets == 1 else f"{c.assoc}-way set-associative")
    print(f"Trace        : {a.trace}")
    print(f"Cache        : {c.capacity} B, {c.block_size} B blocks, {org}, "
          f"{c.num_sets} sets, policy={c.policy}")
    print(f"Address split: tag | {c.index_bits} index bits | {c.offset_bits} offset bits")
    print(f"Accesses     : {s['accesses']}")
    print(f"Hits         : {s['hits']}")
    print(f"Misses       : {s['misses']}")
    print(f"Hit rate     : {s['hit_rate']:.4f}  ({s['hit_rate']*100:.2f}%)")
    print(f"Miss rate    : {s['miss_rate']:.4f}  ({s['miss_rate']*100:.2f}%)")


if __name__ == "__main__":
    main()
