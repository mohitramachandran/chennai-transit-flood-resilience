"""Step 5: which 5 stations to protect first, and when protection stops being enough (tipping point)."""
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config as C
import sim

G, nodes, names, W, p = sim.load(with_walks=True)
U, L = sim.draw_years(len(nodes))
e0 = sim.efficiency(W)
n = len(nodes)
K = C.K_PROTECT


def eal(protect_idx, uplift=1.0):
    mask = np.zeros(n, bool)
    mask[list(protect_idx)] = True
    return sim.simulate(W, p, U, L, uplift=uplift, protected=mask, e0=e0).mean()


base = eal([])
candidates = [i for i in range(n) if p[i] > 0]

# Greedy: each round, protect the station that cuts expected yearly loss the most
greedy = []
for step in range(K):
    best = min((c for c in candidates if c not in greedy), key=lambda c: eal(greedy + [c]))
    greedy.append(best)
    print(f"  pick {step + 1}: {names[best]}  -> expected yearly loss {eal(greedy) * 100:.2f}%")

bc = np.array([G.nodes[x]["betweenness"] for x in nodes])
exposed = np.array(candidates)
strategies = {
    "Greedy optimisation": greedy,
    "Most central (exposed only)": list(exposed[np.argsort(-bc[exposed])][:K]),
    "Most exposed (highest flood chance)": list(exposed[np.lexsort((-bc[exposed], -p[exposed]))][:K]),
    "Exposure x centrality": list(exposed[np.argsort(-(p[exposed] * bc[exposed]))][:K]),
}
rows = []
for name, idx in strategies.items():
    e = eal(idx)
    rows.append({"strategy": name, "stations": "; ".join(names[i] for i in idx),
                 "expected_yearly_loss_%": round(e * 100, 2),
                 "loss_reduction_vs_no_protection_%": round((1 - e / base) * 100, 1)})
out = pd.DataFrame(rows)
out.to_csv(C.OUTPUTS / "protection_strategies.csv", index=False)
print(f"\nNo protection: expected yearly loss {base * 100:.2f}%")
print(out.to_string(index=False))

# Tipping point: make floods more frequent until expected loss passes the limit
tip = []
for f in C.TIPPING_UPLIFT:
    tip.append({"flood_chance_x": f, "no_protection_%": round(eal([], f) * 100, 2),
                "greedy_5_protected_%": round(eal(greedy, f) * 100, 2)})
tip = pd.DataFrame(tip)
tip.to_csv(C.OUTPUTS / "tipping_point.csv", index=False)
limit = base * 100
g = tip["greedy_5_protected_%"].values; f = tip.flood_chance_x.values
cross = next((f[i - 1] + (limit - g[i - 1]) * (f[i] - f[i - 1]) / (g[i] - g[i - 1])
              for i in range(1, len(f)) if g[i - 1] <= limit < g[i]), None)
print(f"\nTipping point (limit = today's unprotected loss, {limit:.2f}%):")
print(tip.to_string(index=False))
if cross:
    print(f"With the 5 greedy stations protected, losses stay below today's level until flood chances are about {cross:.2f}x today's.")

# Chart: strategies
fig, ax = plt.subplots(figsize=(8, 3.6))
o = out.sort_values("loss_reduction_vs_no_protection_%")
ax.barh(o.strategy, o["loss_reduction_vs_no_protection_%"],
        color=["#1f4e79" if s == "Greedy optimisation" else "#9db7d1" for s in o.strategy])
for y, v in enumerate(o["loss_reduction_vs_no_protection_%"]):
    ax.text(v + 0.5, y, f"{v:.0f}%", va="center", fontsize=9)
ax.set_xlabel("Cut in expected yearly efficiency loss from protecting 5 stations (%)")
ax.set_title("Protecting exposed stations cuts loss twice as much as protecting the busiest", loc="left", fontsize=9.5)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(C.OUTPUTS / "fig_protection_strategies.png", dpi=200)

# Chart: tipping point
fig, ax = plt.subplots(figsize=(7, 3.8))
ax.plot(tip.flood_chance_x, tip["no_protection_%"], "o-", color="#b03a2e", label="No protection")
ax.plot(tip.flood_chance_x, tip["greedy_5_protected_%"], "o-", color="#1f4e79", label="5 greedy stations protected")
ax.axhline(limit, color="#555", ls=":", lw=1)
ax.text(f[-1], limit + 0.6, "Today's loss, no protection", fontsize=8, ha="right")
if cross:
    ax.axvline(cross, color="#1f4e79", ls=":", lw=1)
    ax.text(cross + 0.03, g.min(), f"Tipping point ~{cross:.1f}x", fontsize=8, color="#1f4e79")
ax.set_xlabel("Flood chances multiplied by (1.0 = today)")
ax.set_ylabel("Expected yearly efficiency loss (%)")
ax.set_title("When does protecting 5 stations stop being enough?", loc="left", fontsize=10)
ax.legend(fontsize=8)
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(C.OUTPUTS / "fig_tipping_point.png", dpi=200)

# Map: the greedy stations on the network
st = gpd.read_file(C.PROCESSED / "station_exposure.geojson").set_index("stop_id")
fig, ax = plt.subplots(figsize=(8, 10))
for u, v, k in G.edges(data="kind"):
    a, b = G.nodes[u], G.nodes[v]
    ax.plot([a["lon"], b["lon"]], [a["lat"], b["lat"]], color="#999" if k == "rail" else "#bbb",
            lw=1.2, ls="-" if k == "rail" else ":", zorder=1)
risk = st.loc[[nodes[i] for i in candidates]]
ax.scatter(risk.geometry.x, risk.geometry.y, s=25, color="#e67e22", zorder=2, label="Station with a flood chance")
pick = st.loc[[nodes[i] for i in greedy]]
ax.scatter(pick.geometry.x, pick.geometry.y, s=140, color="#1f4e79", edgecolor="white", zorder=3,
           label="Protect first (greedy 5)")
for rank, i in enumerate(greedy, 1):
    r = st.loc[nodes[i]]
    ax.annotate(f"{rank}. {names[i].replace('Puratchi Thalaivar Dr.M.G.Ramachandran ', '')}",
                (r.geometry.x, r.geometry.y), xytext=(10, 8 - rank * 9), textcoords="offset points",
                fontsize=8, fontweight="bold", zorder=4,
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#999", lw=0.5),
                arrowprops=dict(arrowstyle="-", color="#555", lw=0.6))
ax.set_xlim(80.12, 80.33)
ax.set_ylim(12.88, 13.24)
ax.set_aspect(1 / 0.974)
ax.set_axis_off()
ax.legend(loc="lower right", fontsize=8)
ax.set_title("Five stations to protect first", loc="left", fontsize=11)
fig.tight_layout()
fig.savefig(C.OUTPUTS / "fig_protection_map.png", dpi=200)
print("\nsaved protection_strategies.csv, tipping_point.csv and 3 figures in outputs/")
