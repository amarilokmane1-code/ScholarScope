"""
Author: Lokmane AMARI
figures.py - figures of the v3 research layer (lab/results/*.json -> analytics/figures/*.png)."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "analytics" / "figures"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID,
                     "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT2,
                     "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 200})

lp = json.loads((HERE / "results" / "linkpred.json").read_text(encoding="utf-8"))
fc = json.loads((HERE / "results" / "forecast.json").read_text(encoding="utf-8"))

# ------------------------------------------- figure 6: link prediction, lift over random
retro, pros = lp["retrospective"], lp["prospective_2026"]
rows = [("Preferential attachment", "pref_attach"), ("Common neighbours", "cn"),
        ("Adamic-Adar", "adamic_adar"), ("Katz", "katz"),
        ("Time-decayed Adamic-Adar (ours)", "aa_decay"), ("Logistic model (ours)", "logistic")]


def lift(block, key, base):
    v = block["models"].get(key) if "models" in block else None
    v = v or block.get("heuristics", {}).get(key) or block.get(key)
    return v["ap"] / base


b_retro, b_pros = retro["random"]["ap"], pros["random"]["ap"]
vals = [(lab, lift(retro, k, b_retro), pros[k]["ap"] / b_pros if k in pros else None)
        for lab, k in rows]
fig, ax = plt.subplots(figsize=(7.2, 3.4))
h = 0.36
for i, (lab, r, p) in enumerate(vals):
    for j, (v, c) in enumerate([(r, SERIES[0]), (p, SERIES[1])]):
        if v is None:
            continue
        y = i + (0.5 - j) * (h + 0.04)
        ax.barh(y, v, height=h, color=c)
        ax.text(v + 0.3, y, f"{v:.1f}x", va="center", fontsize=7.5, color=TEXT)
ax.set_yticks(range(len(vals)), [v[0] for v in vals])
ax.axvline(1, color=TEXT2, lw=0.8, ls="--")
ax.text(1.25, len(vals) - 0.45, "random = 1x", fontsize=7.5, color=TEXT2)
ax.grid(axis="x", color=GRID, lw=0.6)
ax.set_axisbelow(True)
ax.set_xlabel("average precision / random average precision")
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=SERIES[0], label="backtest: new links 2023-2025"),
                   plt.Rectangle((0, 0), 1, 1, color=SERIES[1], label="hold-out year 2026")],
          frameon=False, fontsize=7.5, loc="lower right")
fig.tight_layout()
fig.savefig(FIG / "linkpred_lift.png", bbox_inches="tight")
plt.close(fig)

# ------------------------------------- figure 7: citation history and 2027 forecast
hist, f27 = fc["seed_history"], fc["seed_forecast_2027"]
order = sorted(hist)
fig, ax = plt.subplots(figsize=(7.2, 3.4))
ends = []
for i, name in enumerate(order):
    ys = sorted((int(y), v) for y, v in hist[name].items())
    ax.plot([y for y, _ in ys], [v for _, v in ys], color=SERIES[i], lw=2, marker="o", ms=3.5,
            mec="white", mew=0.8)
    f = f27[name]
    ax.plot([2026, 2027], [ys[-1][1], f["forecast_2027"]], color=SERIES[i], lw=1.6, ls=":")
    ax.errorbar(2027, f["forecast_2027"], yerr=[[f["forecast_2027"] - f["interval80"][0]],
                                                [f["interval80"][1] - f["forecast_2027"]]],
                fmt="o", color=SERIES[i], ms=5, capsize=3, lw=1.2, mec="white")
    ends.append([f["forecast_2027"], name])
ends.sort()
last = -1e9
for v, name in ends:
    yv = max(v, last + 70)
    last = yv
    ax.annotate(name, (2027, v), xytext=(2027.35, yv), fontsize=8, color=TEXT, va="center",
                annotation_clip=False)
ax.axvspan(2026.5, 2027.5, color="#f3f3f3", zorder=0)
top = max(f["interval80"][1] for f in f27.values()) * 1.12
ax.set_ylim(-30, top)
ax.text(2027, top * 0.99, "2027 forecast, 80% interval", ha="center", va="top",
        fontsize=7.5, color=TEXT2)
ax.set_xlim(2014.6, 2029.2)
ax.set_xticks(range(2015, 2028, 2))
ax.grid(axis="y", color=GRID, lw=0.6)
ax.set_ylabel("citations received in the year")
fig.tight_layout()
fig.savefig(FIG / "citation_forecast.png", bbox_inches="tight")
plt.close(fig)
print("figures written")
