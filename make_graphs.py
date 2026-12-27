#!/usr/bin/env python3
"""Read results/all_results.csv -> graphs/*.png and results/table_*.csv"""
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

os.makedirs("graphs", exist_ok=True)
d = pd.read_csv("results/all_results.csv", keep_default_na=False)
d["label"] = d.variant + " " + d.input_size
WL = ["matmul", "traversal", "search"]
TITLES = {"matmul": "Matrix multiplication", "traversal": "Array vs linked list",
          "search": "Linear vs binary search"}
ASSOC = ["direct", "2-way", "4-way", "8-way", "full"]
STYLE = {}
for i, lab in enumerate(sorted(d.label.unique())):
    STYLE[lab] = dict(marker="osd^v<>x*ph"[i % 11], color=plt.cm.tab20(i % 20))


def panels(df, xcol, xlabel, fname, title, order=None, logx=False):
    fig, axes = plt.subplots(3, 1, figsize=(9, 11), sharey=True)
    for ax, w in zip(axes, WL):
        for lab, g in df[df.workload == w].groupby("label"):
            g = g.groupby(xcol).hit_rate.mean()
            if order:
                g = g.reindex(order)
            ax.plot([str(i) for i in g.index], g.values, label=lab, lw=1.8, ms=6, **STYLE[lab])
        ax.set_title(TITLES[w]); ax.set_xlabel(xlabel); ax.grid(alpha=.3)
        ax.legend(fontsize=7.5, loc="best")
    for ax in axes:
        ax.set_ylabel("Hit rate")
    axes[0].set_ylim(0.3, 1.02)
    fig.suptitle(title, fontsize=12); fig.tight_layout()
    fig.savefig(f"graphs/{fname}.png", dpi=140); plt.close(fig)


lru = d[d.policy.isin(["LRU", "none"])]
# 1. capacity (32B block, 4-way, LRU)
s = lru[(lru.block_B == 32) & (lru.associativity == "4-way")]
panels(s, "capacity_B", "Cache capacity (bytes)", "fig1_capacity",
       "Effect of cache capacity (32 B blocks, 4-way, LRU)")
# 2. block size (4KB, 4-way, LRU)
s = lru[(lru.capacity_B == 4096) & (lru.associativity == "4-way")]
panels(s, "block_B", "Block size (bytes)", "fig2_blocksize",
       "Effect of block size (4 KB cache, 4-way, LRU)")
# 3. associativity (4KB, 32B, LRU)
s = lru[(lru.capacity_B == 4096) & (lru.block_B == 32)]
panels(s, "associativity", "Associativity", "fig3_associativity",
       "Effect of associativity (4 KB cache, 32 B blocks, LRU)", order=ASSOC)

# 4. replacement policy (grouped bars) - two settings
fig, axes = plt.subplots(2, 1, figsize=(10, 10), sharey=True)
for ax, (cap, blk, a, nm) in zip(axes, [(2048, 32, "4-way", "2 KB, 32 B, 4-way"),
                                        (1024, 32, "full", "1 KB, 32 B, fully associative")]):
    p = d[(d.capacity_B == cap) & (d.block_B == blk) & (d.associativity == a)] \
        .pivot_table(index="label", columns="policy", values="hit_rate")[["LRU", "FIFO", "RANDOM"]]
    p.plot.bar(ax=ax, width=.8); ax.set_title(nm); ax.set_xlabel("")
    ax.grid(axis="y", alpha=.3); ax.set_ylim(0.3, 1.12); ax.legend(ncol=3, loc="upper center")
    ax.tick_params(axis="x", rotation=75, labelsize=8)
for ax in axes:
    ax.set_ylabel("Hit rate")
fig.suptitle("Replacement policy comparison", fontsize=12)
fig.tight_layout(); fig.savefig("graphs/fig4_policy.png", dpi=140); plt.close(fig)

# 5. unexpected-behaviour case study: matmul ijk N=64, capacity vs associativity
fig, axes = plt.subplots(2, 1, figsize=(9, 8))
for ax, tr in zip(axes, ["matmul_ijk_n64", "matmul_ijk_n32"]):
    s = lru[(lru.trace == tr) & (lru.block_B == 32)]
    for a in ASSOC:
        g = s[s.associativity == a].sort_values("capacity_B")
        ax.plot(g.capacity_B.astype(str), g.hit_rate, marker="o", label=a, lw=2)
    ax.set_title(f"{tr}: hit rate vs capacity (32 B blocks, LRU)")
    ax.set_xlabel("Capacity (bytes)"); ax.set_ylabel("Hit rate"); ax.grid(alpha=.3)
    ax.legend(title="associativity")
fig.tight_layout(); fig.savefig("graphs/fig5_unexpected_matmul.png", dpi=140); plt.close(fig)

# 6. ijk vs ikj head to head and LRU-vs-Random pathology
fig, axes = plt.subplots(2, 1, figsize=(9, 8))
s = lru[(lru.workload == "matmul") & (lru.block_B == 32) & (lru.associativity == "4-way")]
for lab, g in s.groupby("label"):
    axes[0].plot(g.capacity_B.astype(str), g.hit_rate, marker="o", label=lab, lw=2)
axes[0].set_title("Loop order: ijk vs ikj (32 B, 4-way, LRU)"); axes[0].legend(); axes[0].grid(alpha=.3)
axes[0].set_xlabel("Capacity (bytes)"); axes[0].set_ylabel("Hit rate")
s = d[(d.trace == "matmul_ijk_n32") & (d.block_B == 32) & (d.associativity == "full")]
for pol in ["LRU", "FIFO", "RANDOM"]:
    g = s[s.policy == pol].sort_values("capacity_B")
    axes[1].plot(g.capacity_B.astype(str), g.hit_rate, marker="o", label=pol, lw=2)
axes[1].set_title("matmul_ijk_n32, fully associative: policy vs capacity")
axes[1].set_xlabel("Capacity (bytes)"); axes[1].grid(alpha=.3); axes[1].legend()
fig.tight_layout(); fig.savefig("graphs/fig6_loop_order_and_policy.png", dpi=140); plt.close(fig)

# ---- tables (CSV + markdown) ----
def tbl(df, idx, col, name, order=None):
    t = df.pivot_table(index=idx, columns=col, values="hit_rate", aggfunc="mean").round(3)
    if order:
        t = t[order]
    t.to_csv(f"results/table_{name}.csv")
    return t

T = {}
T["capacity"] = tbl(lru[(lru.block_B == 32) & (lru.associativity == "4-way")], "trace", "capacity_B", "capacity")
T["blocksize"] = tbl(lru[(lru.capacity_B == 4096) & (lru.associativity == "4-way")], "trace", "block_B", "blocksize")
T["assoc"] = tbl(lru[(lru.capacity_B == 4096) & (lru.block_B == 32)], "trace", "associativity", "assoc", ASSOC)
T["policy"] = tbl(d[(d.capacity_B == 1024) & (d.block_B == 32) & (d.associativity == "full")], "trace", "policy", "policy_1KB_full", ["LRU", "FIFO", "RANDOM"])
T["policy2"] = tbl(d[(d.capacity_B == 2048) & (d.block_B == 32) & (d.associativity == "4-way")], "trace", "policy", "policy_2KB_4way", ["LRU", "FIFO", "RANDOM"])
T["policy_avg"] = tbl(d[d.associativity.isin(["2-way", "4-way", "8-way", "full"])], "trace", "policy", "policy_avg_all_configs", ["LRU", "FIFO", "RANDOM"])
with open("results/tables.md", "w") as f:
    for k, t in T.items():
        f.write(f"### {k}\n\n{t.to_markdown()}\n\n")

# best configuration per trace
best = d.loc[d.groupby("trace").hit_rate.idxmax()][["trace", "capacity_B", "block_B", "associativity", "policy", "hit_rate"]]
best.to_csv("results/table_best_config.csv", index=False)
# hits / misses / miss rate for every trace at one baseline configuration
base = d[(d.capacity_B == 4096) & (d.block_B == 32) & (d.associativity == "4-way") & (d.policy == "LRU")]
base[["trace", "accesses", "hits", "misses", "hit_rate", "miss_rate"]].sort_values("trace") \
    .round(4).to_csv("results/table_baseline.csv", index=False)
print("graphs and tables written")
