"""Two figures for the appendix with Seaborn. `python -m w2b.figures` writes docs/figures/*.png."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import PercentFormatter

from w2b.contract import ROOT
from w2b.story import lake

INK, SOFT, BLUE, ORANGE = "#1D2A74", "#4A5591", "#3549C4", "#E0662F"
OUT = ROOT / "docs" / "figures"
sns.set_theme(style="white", rc={"text.color": INK, "axes.labelcolor": INK, "xtick.color": SOFT, "ytick.color": SOFT, "font.family": "sans-serif", "axes.edgecolor": "#D9DEEE"})


def on_time_heatmap(con) -> None:
    """Which supplier is late, and since when? Cells with fewer than five lines stay empty."""
    df = con.execute("""
        SELECT s.supplier, d.quarter, AVG(CASE WHEN l.is_late THEN 0.0 ELSE 1.0 END) AS on_time, COUNT(*) AS n
        FROM gold.fact_po_line l JOIN gold.dim_supplier s USING (supplier_id) JOIN gold.dim_date d ON d.date = l.promised_date
        WHERE l.is_due AND l.line_type = 'Stock' GROUP BY 1, 2""").fetchdf()
    most = df.groupby("supplier").n.sum().nlargest(14).index
    grid = df[df.supplier.isin(most) & (df.n >= 5)].pivot(index="supplier", columns="quarter", values="on_time")
    grid = grid.loc[grid.mean(axis=1).sort_values().index]
    fig, ax = plt.subplots(figsize=(8, 5.4))
    ramp = LinearSegmentedColormap.from_list("w2b", ["#E0662F", "#FFFFFF", "#3549C4"])
    sns.heatmap(grid, ax=ax, cmap=ramp, vmin=0, vmax=1, center=.7, annot=True, fmt=".0%", annot_kws={"size": 10}, linewidths=2, linecolor="white", cbar=False)
    ax.set(xlabel="", ylabel="")
    ax.tick_params(length=0)
    fig.suptitle("Share of order lines delivered by the first promised date", x=.02, ha="left", fontsize=14, fontweight="bold", color=INK)
    fig.tight_layout()
    fig.savefig(OUT / "supplier_on_time_seaborn.png", dpi=160)
    plt.close(fig)


def lead_time_curves(con) -> None:
    """Share of orders still missing, by multiples of the promised time. Open orders count for as long as they have waited."""
    df = con.execute("""
        SELECT s.supplier, date_diff('day', l.po_date, COALESCE(l.received_date, DATE '2026-11-30')) * 1.0 / GREATEST(date_diff('day', l.po_date, l.promised_date), 1) AS ratio, l.received_date IS NOT NULL AS arrived
        FROM gold.fact_po_line l JOIN gold.dim_supplier s USING (supplier_id) WHERE l.line_type = 'Stock'""").fetchdf()

    def curve(g: pd.DataFrame) -> pd.DataFrame:
        g = g.sort_values("ratio")
        at_risk = np.arange(len(g), 0, -1)
        return pd.DataFrame({"ratio": g.ratio.to_numpy(), "missing": np.cumprod(1 - g.arrived.to_numpy() / at_risk)})

    everyone = curve(df).assign(who="All suppliers")
    halvorsen = curve(df[df.supplier == "Halvorsen Seal Works"]).assign(who="Halvorsen Seal Works")
    fig, ax = plt.subplots(figsize=(8, 4.4))
    sns.lineplot(pd.concat([everyone, halvorsen], ignore_index=True), x="ratio", y="missing", hue="who", palette=[SOFT, ORANGE], drawstyle="steps-post", errorbar=None, linewidth=2, ax=ax, legend=False)
    ax.axvline(1, color=SOFT, linestyle=(0, (6, 4)), linewidth=1.2)
    ax.text(1.01, .97, "promised date", color=INK, fontsize=10, va="top")
    ax.text(1.36, .43, "Halvorsen Seal Works", color=INK, fontsize=10)
    ax.text(.72, .30, "All suppliers", color=INK, fontsize=10)
    ax.set(xlim=(.5, 1.8), ylim=(0, 1.02), xlabel="Waiting time, as a multiple of the promised time", ylabel="Orders still missing")
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    sns.despine(ax=ax, left=True)
    ax.grid(axis="y", color="#E4E8F4", linewidth=.8)
    fig.suptitle("How long an order from Halvorsen really takes", x=.02, ha="left", fontsize=14, fontweight="bold", color=INK)
    fig.tight_layout()
    fig.savefig(OUT / "lead_time_seaborn.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    con = lake()
    on_time_heatmap(con)
    lead_time_curves(con)
    print("2 figures written")
