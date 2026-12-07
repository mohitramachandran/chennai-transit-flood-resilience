"""Step 4: simulate 1,000 years of floods on the rail network, today and with more frequent floods."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config as C
import sim

rows, dists = [], {}
# Losses are measured against the full network WITH walking links, so both rows share one yardstick
e_ref = sim.efficiency(sim.load(with_walks=True)[3])
for label, walks in [("with walking links", True), ("without walking links", False)]:
    G, nodes, names, W, p = sim.load(with_walks=walks)
    U, L = sim.draw_years(len(nodes))
    e0 = e_ref
    for up in C.CLIMATE_UPLIFT:
        loss = sim.simulate(W, p, U, L, uplift=1 + up, e0=e0)
        flood_years = loss > 0
        if not walks:   # the missing walks cost efficiency every year, flood or not
            base_gap = 1 - sim.efficiency(W) / e_ref
            loss = np.where(loss > 0, loss, base_gap)
        rows.append({"network": label, "climate": f"+{int(up*100)}%",
                     "expected_yearly_loss_%": round(loss.mean() * 100, 2),
                     "years_with_disruption_%": round(flood_years.mean() * 100, 1),
                     "loss_in_a_disruption_year_%": round(loss[flood_years].mean() * 100, 1) if flood_years.any() else 0,
                     "1_in_20_year_loss_%": round(np.percentile(loss, 95) * 100, 1),
                     "1_in_100_year_loss_%": round(np.percentile(loss, 99) * 100, 1)})
        dists[(label, up)] = loss

out = pd.DataFrame(rows)
out.to_csv(C.OUTPUTS / "simulation_summary.csv", index=False)
print(f"Stations with a flood chance > 0: {(p > 0).sum()} of {len(p)}")
print(out.to_string(index=False))

# Chart: share of years with at least a given loss (exceedance curve), today vs +25%
fig, ax = plt.subplots(figsize=(7, 4.2))
for (label, up), ls, col in [(("with walking links", 0.0), "-", "#1f4e79"), (("with walking links", 0.25), "--", "#1f4e79"),
                             (("without walking links", 0.0), "-", "#b03a2e")]:
    loss = np.sort(dists[(label, up)])[::-1] * 100
    share = np.arange(1, len(loss) + 1) / len(loss) * 100
    ax.step(share, loss, where="post", ls=ls, color=col, lw=1.6,
            label=f"{label}, climate +{int(up*100)}%")
ax.set_xlim(0, 25)
ax.set_xlabel("Share of years (%)")
ax.set_ylabel("Network efficiency lost (%)")
ax.set_title("How often the rail network loses how much, 1,000 simulated years", loc="left", fontsize=10)
ax.grid(alpha=0.3)
ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(C.OUTPUTS / "fig_loss_exceedance.png", dpi=200)
print("saved outputs/simulation_summary.csv, outputs/fig_loss_exceedance.png")
