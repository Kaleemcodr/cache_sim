"""Server side of the Workloads page (used by ui_server.py)."""
from cache_sim import Cache, parse_address
from workloads import programs as P

CAPACITIES = [1024, 2048, 4096, 8192, 16384, 32768, 65536, 131072, 262144]
BLOCKS = [16, 32, 64, 128]
ASSOCS = [1, 2, 4, 8, 16, 0]
POLICIES = ["LRU", "FIFO", "RANDOM"]
MAX_UPLOAD = 2_000_000


def options():
    return dict(catalogue=P.CATALOGUE, capacities=CAPACITIES, blocks=BLOCKS,
                assocs=ASSOCS, policies=POLICIES)


def _config(q):
    cfg = (int(q["capacity"]), int(q["block"]), int(q["assoc"]), str(q["policy"]).upper())
    if cfg[0] not in CAPACITIES or cfg[1] not in BLOCKS or cfg[2] not in ASSOCS or cfg[3] not in POLICIES:
        raise ValueError("unsupported cache setting")
    return cfg


def _pick(q):
    return str(q["workload"]), str(q["variant"]), int(q["size"])


def run(q):
    wl, v, n = _pick(q)
    cfg = _config(q)
    stats = P.measure(wl, v, n, *cfg)
    tr, note = P.build(wl, v, n)
    off, idx = stats["offset_bits"], stats["index_bits"]
    preview = [dict(op="W" if w else "R", address=f"0x{a:X}", tag=f"0x{a >> (off + idx):X}",
                    index=(a >> off) & (stats["num_sets"] - 1), offset=a & ((1 << off) - 1))
               for a, w in zip(tr.addr[:50], tr.wr[:50])]
    return dict(stats=stats, note=note, preview=preview)


def graphs(q):
    wl, v, n = _pick(q)
    cap, blk, assoc, pol = _config(q)

    def point(label, c=cap, b=blk, a=assoc, p=pol):
        s = P.measure(wl, v, n, c, b, a, p)
        return dict(label=label, hits=s["hits"], misses=s["misses"],
                    accesses=s["accesses"], hit_rate=s["hit_rate"])

    ways = cap // blk
    caps = [c for c in CAPACITIES if c // blk >= (assoc or 1)]
    charts = [
        dict(title="Associativity", points=[
            point("direct" if a == 1 else "full" if a == 0 else f"{a}-way", a=a)
            for a in ASSOCS if a <= ways]),
        dict(title="Block size (bytes)", points=[
            point(str(b), b=b) for b in BLOCKS if cap // b >= (assoc or 1)]),
        dict(title="Capacity (KB)", points=[point(str(c // 1024), c=c) for c in caps]),
        dict(title="Replacement policy", points=[point(p, p=p) for p in POLICIES]),
    ]
    return dict(charts=charts, note=P.build(wl, v, n)[1])


def compare(q):
    wl, n = str(q["workload"]), int(q["size"])
    cfg = _config(q)
    info = P.CATALOGUE.get(wl)
    if not info:
        raise ValueError("unknown workload")
    rows = []
    for v in info["pair"]:
        s = P.measure(wl, v, n, *cfg)
        rows.append(dict(name=info["variants"][v], note=P.build(wl, v, n)[1], **s))
    return dict(rows=rows)


def upload(q):
    """Simulate an uploaded trace (same format rules as cache_sim.read_trace)."""
    cfg = _config(q)
    addresses = []
    for line_no, line in enumerate(str(q.get("text", "")).splitlines(), 1):
        for token in line.split("#")[0].replace(",", " ").split():
            if token.upper() in ("R", "W"):
                continue
            try:
                addresses.append(parse_address(token))
            except ValueError:
                raise ValueError(f"line {line_no}: '{token}' is not a valid address "
                                 "(hex needs 0x; other numbers are decimal)")
        if len(addresses) > MAX_UPLOAD:
            raise ValueError(f"too many addresses (max {MAX_UPLOAD:,}); use cache_sim.py")
    if not addresses:
        raise ValueError("the file has no addresses")
    cache = Cache(*cfg).run(addresses)
    return dict(stats=dict(cache.stats(), num_sets=cache.num_sets))


ROUTES = {"/api/workload": run, "/api/graphs": graphs, "/api/compare": compare,
          "/api/upload": upload}
