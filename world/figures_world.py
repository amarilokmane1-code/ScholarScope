"""
Author: Lokmane AMARI
figures_world.py - figures of the world layer (v4) for the report, in the "atlas" style of the
web app: world map (output + strongest partnerships), share of world output, forecast test.
"""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, LogNorm  # noqa: E402
from matplotlib.patches import FancyArrowPatch  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "analytics" / "figures"
NAVY, SKY, PINK, INK2, RULE = "#0a2540", "#8fd3ff", "#ff5c8a", "#a9c2dc", "#1d4369"
SER = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#9887ef"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "figure.dpi": 220})

R = json.loads((HERE / "results" / "world_results.json").read_text(encoding="utf-8"))
W = json.loads((HERE / "data" / "world.json").read_text(encoding="utf-8"))
META = {c["iso2"]: c for c in json.loads((HERE / "data" / "countries.json").read_text(encoding="utf-8"))}
TOPO = json.loads((HERE / "data" / "world-110m.json").read_text(encoding="utf-8"))
YEARS = sorted(int(y) for y in W["output"])
LAST = str(YEARS[-1])
NAME = lambda c: META[c]["name"] if c in META else c


# ------------------------------------------------------------- topojson -> polygons
def decode_arcs(topo):
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)
    return arcs


def ring(arcs, idx):
    pts = []
    for i in idx:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        pts.extend(a if not pts else a[1:])
    return pts


def proj(lon, lat):
    """Equal Earth projection (Šavrič, Patterson & Jenny 2018)."""
    A1, A2, A3, A4 = 1.340264, -0.081106, 0.000893, 0.003796
    t = math.asin(math.sqrt(3) / 2 * math.sin(math.radians(lat)))
    t2, t6 = t * t, t ** 6
    x = 2 * math.sqrt(3) * math.radians(lon) * math.cos(t) / (3 * (A1 + 3 * A2 * t2 + t6 * (7 * A3 + 9 * A4 * t2)))
    y = t * (A1 + A2 * t2 + t6 * (A3 + A4 * t2))
    return x, y


def countries():
    arcs = decode_arcs(TOPO)
    num2iso = {str(int(m["iso_n"])): k for k, m in META.items() if m["iso_n"]}
    out = []
    for g in TOPO["objects"]["countries"]["geometries"]:
        polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]] if g["type"] == "Polygon" else []
        iso = num2iso.get(str(int(g["id"]))) if g.get("id") else None
        for poly in polys:
            r = ring(arcs, poly[0])
            # split rings crossing the antimeridian (Russia, Fiji): drop the far side
            if max(p[0] for p in r) - min(p[0] for p in r) > 300:
                r = [p for p in r if p[0] > 0] if sum(p[0] > 0 for p in r) > len(r) / 2 else [p for p in r if p[0] < 0]
            out.append((iso, [proj(*p) for p in r]))
    return out


def world_map(path, w=7.2, h=3.9, n_arcs=30):
    fig = plt.figure(figsize=(w, h), facecolor=NAVY)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor(NAVY)
    ax.axis("off")
    cmap = LinearSegmentedColormap.from_list("sea", ["#173f66", "#2e78b3", SKY])
    out = W["output"][LAST]
    norm = LogNorm(100, max(out.values()))
    polys, cols = [], []
    for iso, pts in countries():
        v = out.get(iso) if iso else None
        polys.append(pts)
        cols.append(cmap(norm(v)) if v else "#11304f")
    ax.add_collection(PolyCollection(polys, facecolors=cols, edgecolors=NAVY, linewidths=0.25))
    pairs = [p for p in R["pairs_2025"] if p[0] in META and p[1] in META][:n_arcs]
    top = pairs[0][2]
    for a, b, n in pairs:
        p1, p2 = proj(META[a]["lon"], META[a]["lat"]), proj(META[b]["lon"], META[b]["lat"])
        ax.add_patch(FancyArrowPatch(p1, p2, connectionstyle="arc3,rad=-0.25", arrowstyle="-",
                                     color=PINK if n == top else SKY, lw=0.4 + 2.6 * n / top,
                                     alpha=0.35 + 0.55 * n / top))
    ax.set_xlim(-2.75, 2.75)
    ax.set_ylim(-1.05, 1.42)
    ax.set_aspect("equal")
    fig.savefig(path, facecolor=NAVY)
    plt.close(fig)


def share_chart(path):
    tot = W["with_country"]
    top = sorted(R["egos"], key=lambda c: -W["output"][LAST][c] / tot[LAST])[:6]
    fig, ax = plt.subplots(figsize=(7.2, 3.3))
    ends = []
    for k, c in enumerate(top):
        ys = [W["output"][str(y)].get(c, 0) / tot[str(y)] * 100 for y in YEARS]
        ax.plot(YEARS, ys, color=SER[k], lw=2)
        ax.plot(YEARS[-1], ys[-1], "o", color=SER[k], ms=4.5, mec="white", mew=1)
        ends.append([ys[-1], c])
    ends.sort()
    last = -9
    for v, c in ends:
        yv = max(v, last + 2.2)
        last = yv
        ax.text(YEARS[-1] + 0.6, yv, f"{NAME(c)} {v:.0f}%", va="center", fontsize=8, color="#191919")
    ax.set_xlim(YEARS[0] - 0.5, YEARS[-1] + 6.5)
    ax.set_ylabel("share of world papers (%)", color="#555")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#ccc")
    ax.tick_params(colors="#555")
    ax.grid(axis="y", color="#e6e6e6", lw=0.6)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def forecast_chart(path):
    fc = [r for r in R["forecast_2027"] if r["n_2025"] >= 3000]
    fast = sorted(fc, key=lambda r: -r["growth"])[:10][::-1]
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    for i, r in enumerate(fast):
        ax.barh(i, r["n_2025"], height=0.5, color=SER[0])
        ax.plot([r["lo"], r["hi"]], [i, i], color=PINK, lw=1.6)
        ax.plot(r["f_2027"], i, "o", color=PINK, ms=5.5, mec="white", mew=1)
        ax.text(r["hi"] + 120, i, f"+{r['growth'] * 100:.0f}%", va="center", fontsize=7.5, color="#191919")
    ax.set_yticks(range(len(fast)), [f"{NAME(r['a'])} – {NAME(r['b'])}" for r in fast], fontsize=8)
    ax.set_xlabel("joint papers (bar: 2025; dot: 2027 forecast; line: 80% interval)", color="#555")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#ccc")
    ax.tick_params(colors="#555")
    ax.grid(axis="x", color="#e6e6e6", lw=0.6)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    world_map(FIG / "world_map.png")
    world_map(FIG / "cover_map.png", w=8.27, h=4.6, n_arcs=40)
    share_chart(FIG / "world_share.png")
    forecast_chart(FIG / "world_forecast.png")
    print("world figures written")
