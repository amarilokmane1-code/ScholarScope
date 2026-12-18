"""
Author: Lokmane AMARI

analyze.py - network & bibliometric analysis of the database (v2).

Reads the database through the same SQL layer used by the tests (SQLite translation of the
Oracle scripts), then:
  * builds the co-authorship graph from the view V_COAUTHOR_EDGES and computes classic
    network indicators (density, clustering, degree / betweenness centrality) and the
    research communities (greedy modularity maximisation, Clauset-Newman-Moore);
  * draws the figures used in the report (analytics/figures/*.png);
  * writes analytics/metrics.json (numbers quoted in the report)
  * writes dashboard/data.js (data of the interactive dashboard, dashboard/index.html).

Usage:  python analytics/analyze.py
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402
from networkx.algorithms.community import greedy_modularity_communities, modularity  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from sqlite_db import build_db  # noqa: E402

FIG = ROOT / "analytics" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

# validated categorical palette (fixed order) + text inks
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]
GREY, TEXT, TEXT2, GRID = "#b8b8b8", "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID,
                     "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT2,
                     "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 200})

con = build_db()
q = lambda sql, *a: con.execute(sql, a).fetchall()

names = dict(q("SELECT researcher_id, full_name FROM RESEARCHERS"))
seeds = [r for (r,) in q("SELECT researcher_id FROM RESEARCHERS WHERE is_seed='Y' "
                         "ORDER BY full_name")]
npapers = dict(q("SELECT researcher_id, COUNT(*) FROM AUTHORSHIPS GROUP BY researcher_id"))

# ------------------------------------------------------------------ graph
G = nx.Graph()
G.add_nodes_from(names)
for s, d, w in q("SELECT src, dst, weight FROM V_COAUTHOR_EDGES WHERE src < dst"):
    G.add_edge(s, d, weight=w)

comms = sorted(greedy_modularity_communities(G, weight="weight"), key=len, reverse=True)
comm_of = {n: i for i, c in enumerate(comms) for n in c}
deg = nx.degree_centrality(G)
btw = nx.betweenness_centrality(G, weight=None)
metrics = {
    "nodes": G.number_of_nodes(), "edges": G.number_of_edges(),
    "density": round(nx.density(G), 3),
    "avg_clustering": round(nx.average_clustering(G), 3),
    "diameter": nx.diameter(G) if nx.is_connected(G) else None,
    "avg_shortest_path": round(nx.average_shortest_path_length(G), 2) if nx.is_connected(G) else None,
    "components": nx.number_connected_components(G),
    "n_communities": len(comms),
    "community_sizes": [len(c) for c in comms],
    "modularity": round(modularity(G, comms, weight="weight"), 3),
    "top_betweenness": [[names[n], round(v, 3)] for n, v in
                        sorted(btw.items(), key=lambda x: -x[1])[:6]],
    "top_degree": [[names[n], G.degree(n)] for n, _ in sorted(deg.items(), key=lambda x: -x[1])[:6]],
    "seed_community": {names[s]: comm_of[s] + 1 for s in seeds},
}

# ------------------------------------------------- figure 3: the network
pos = nx.spring_layout(G, weight="weight", seed=7, k=0.32, iterations=300)
fig, ax = plt.subplots(figsize=(7.2, 5.4))
ax.axis("off")
widths = [0.25 + 0.45 * G[u][v]["weight"] for u, v in G.edges]
nx.draw_networkx_edges(G, pos, ax=ax, width=widths, edge_color="#c9c9c9", alpha=0.7)
col = lambda n: SERIES[comm_of[n]] if comm_of[n] < 3 else GREY   # 3 hues max, rest folded
for is_seed in (False, True):
    nodes = [n for n in G if (n in seeds) == is_seed]
    nx.draw_networkx_nodes(G, pos, nodelist=nodes, ax=ax,
                           node_size=[22 + 26 * npapers.get(n, 1) for n in nodes],
                           node_color=[col(n) for n in nodes],
                           edgecolors="#ffffff" if not is_seed else TEXT,
                           linewidths=0.8 if not is_seed else 1.6)
for s in seeds:
    x, y = pos[s]
    ax.annotate(names[s], (x, y), xytext=(0, 13), textcoords="offset points", ha="center",
                fontsize=8.5, fontweight="bold", color=TEXT,
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.85))
handles = [plt.Line2D([], [], marker="o", ls="", color=SERIES[i], markersize=7,
                      label=f"Community {i + 1} ({len(comms[i])} researchers)")
           for i in range(min(3, len(comms)))]
if len(comms) > 3:
    handles.append(plt.Line2D([], [], marker="o", ls="", color=GREY, markersize=7,
                              label=f"Other communities ({sum(len(c) for c in comms[3:])})"))
handles.append(plt.Line2D([], [], marker="o", ls="", mfc="white", mec=TEXT, mew=1.6,
                          markersize=7, label="Seed researcher (black ring)"))
ax.legend(handles=handles, loc="lower left", frameon=False, fontsize=7.5)
ax.set_title("Co-authorship network: node size = papers in the database, edge width = joint papers",
             fontsize=8.5, color=TEXT2, loc="left")
fig.tight_layout()
fig.savefig(FIG / "network.png", bbox_inches="tight")
plt.close(fig)

# ---------------------------------------- figure 4: citations per year (lines)
series = {}
for name, year, n in q("""SELECT r.full_name, c.cit_year, SUM(c.n_citations)
        FROM RESEARCHERS r JOIN AUTHORSHIPS a ON a.researcher_id = r.researcher_id
        JOIN CITATIONS_BY_YEAR c ON c.publication_id = a.publication_id
        WHERE r.is_seed='Y' AND c.cit_year BETWEEN 2019 AND 2025
        GROUP BY r.full_name, c.cit_year ORDER BY 1, 2"""):
    series.setdefault(name, {})[year] = n
years = list(range(2019, 2026))
order = sorted(series)                     # fixed (alphabetical) order -> fixed colours
fig, ax = plt.subplots(figsize=(7.2, 3.3))
ends = []
for i, name in enumerate(order):
    ys = [series[name].get(y, 0) for y in years]
    ax.plot(years, ys, color=SERIES[i], lw=2, marker="o", ms=4.5, mec="white", mew=1)
    ends.append([ys[-1], name, SERIES[i]])
ends.sort()
last = -1e9
for v, name, c in ends:                    # direct labels at line ends, de-collided
    yv = max(v, last + 55)
    last = yv
    ax.annotate(name, (years[-1], v), xytext=(years[-1] + 0.15, yv), fontsize=8, color=TEXT,
                va="center", annotation_clip=False)
ax.set_xlim(2018.7, 2026.6)
ax.set_xticks(years)
ax.grid(axis="y", color=GRID, lw=0.6)
ax.set_ylabel("citations received in the year")
ax.set_title("Citations received per year by the papers of each seed researcher (2019-2025)",
             fontsize=8.5, color=TEXT2, loc="left")
fig.tight_layout()
fig.savefig(FIG / "citations_per_year.png", bbox_inches="tight")
plt.close(fig)

# ------------------------------------- figure 5: h-index DB vs OpenAlex (bars)
rows = q("""SELECT full_name, h_index, FN_H_INDEX(researcher_id) FROM RESEARCHERS
            WHERE is_seed='Y' ORDER BY full_name""")
fig, ax = plt.subplots(figsize=(7.2, 2.6))
bw = 0.36
for j, (label, idx, c) in enumerate([("h-index on the papers in the database", 2, SERIES[0]),
                                      ("global h-index (OpenAlex)", 1, SERIES[1])]):
    xs = [i + (j - 0.5) * (bw + 0.03) for i in range(len(rows))]
    bars = ax.bar(xs, [r[idx] for r in rows], width=bw, color=c, label=label)
    for b, r in zip(bars, rows):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.8, r[idx], ha="center",
                fontsize=7.5, color=TEXT)
ax.set_xticks(range(len(rows)), [r[0] for r in rows])
ax.grid(axis="y", color=GRID, lw=0.6)
ax.set_axisbelow(True)
ax.legend(frameon=False, fontsize=7.5, loc="upper left", ncol=2, bbox_to_anchor=(0, 1.18))
fig.tight_layout()
fig.savefig(FIG / "h_index.png", bbox_inches="tight")
plt.close(fig)

(ROOT / "analytics" / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=1),
                                                 encoding="utf-8")

# -------------------------------------------------------- dashboard data
pubs = q("""SELECT p.publication_id, p.title, p.pub_year, p.cited_by_count, v.name, t.field_name
            FROM PUBLICATIONS p LEFT JOIN VENUES v ON v.venue_id = p.venue_id
            LEFT JOIN TOPICS t ON t.topic_name = p.topic_name""")
auth = {}
for pid, rid in q("SELECT publication_id, researcher_id FROM AUTHORSHIPS"):
    auth.setdefault(pid, []).append(rid)
dash = {
    "seeds": [{"id": s, "name": names[s]} for s in seeds],
    "nodes": [{"id": n, "name": names[n], "x": round(float(pos[n][0]), 4),
               "y": round(float(pos[n][1]), 4), "papers": npapers.get(n, 0),
               "community": comm_of[n], "seed": n in seeds, "degree": G.degree(n)} for n in G],
    "edges": [[u, v, G[u][v]["weight"]] for u, v in G.edges],
    "pubs": [{"id": p, "title": t, "year": y, "cites": c, "venue": v, "field": f,
              "authors": auth.get(p, [])} for p, t, y, c, v, f in pubs],
    "cby": {name: [series[name].get(y, 0) for y in years] for name in order},
    "years": years,
    "cites": [list(r) for r in q("SELECT citing_id, cited_id FROM CITES")],
    "metrics": metrics,
}
# v3 research results (if the lab experiments have been run)
LABR = ROOT / "lab" / "results"
if (LABR / "linkpred.json").exists() and (LABR / "forecast.json").exists():
    lp = json.loads((LABR / "linkpred.json").read_text(encoding="utf-8"))
    fc = json.loads((LABR / "forecast.json").read_text(encoding="utf-8"))
    pr = lp["prospective_2026"]
    seed_names = {names[s] for s in seeds}
    dash["lab"] = {
        "forecast": [{"seed": r["a_name"] if r["a_name"] in seed_names else r["b_name"],
                      "other": r["b_name"] if r["a_name"] in seed_names else r["a_name"]}
                     for r in lp["forecast_seed"][:10]],
        "hits10": pr["hits_top"]["10"], "hits100": pr["hits_top"]["100"],
        "lift": round(pr["logistic"]["ap"] / pr["random"]["ap"], 1),
        "auc": pr["logistic"]["auc"], "new_links": pr["new_links_2026"],
        "pairs": pr["candidate_pairs"], "hits": pr.get("hits_examples", [])[:6],
        "cit2027": fc["seed_forecast_2027"],
    }
(ROOT / "dashboard").mkdir(exist_ok=True)
(ROOT / "dashboard" / "data.js").write_text(
    "window.DATA = " + json.dumps(dash, ensure_ascii=False) + ";\n", encoding="utf-8")
print(json.dumps(metrics, ensure_ascii=False, indent=1))
