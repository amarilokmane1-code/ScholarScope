<div align="center">

# ScholarScope

### From four researchers to the whole world

**Crawling, modelling, querying and forecasting the world's research publications**

[![tests](https://github.com/amarilokmane1-code/ScholarScope/actions/workflows/tests.yml/badge.svg)](https://github.com/amarilokmane1-code/ScholarScope/actions/workflows/tests.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-0a2540.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-1d5fa8.svg)
![Oracle SQL](https://img.shields.io/badge/Oracle-SQL%20%26%20PL%2FSQL-ff5c8a.svg)
![Data: OpenAlex](https://img.shields.io/badge/data-OpenAlex%20(CC0)-8fd3ff.svg)

<img src="analytics/figures/world_map.png" alt="World map of research output in 2025 and the 30 largest international partnerships" width="100%">

<sub>Research output of every country in 2025 (lighter = more papers) and the 30 largest international partnerships. The pink arc, China–United States, is the largest of all.</sub>

</div>

---

## Contents

- [What ScholarScope does](#what-scholarscope-does)
- [Key results](#key-results)
- [Architecture](#architecture)
- [Quick start](#quick-start)
- [The five layers in detail](#the-five-layers-in-detail)
  - [1. Crawling OpenAlex](#1-crawling-openalex)
  - [2. Relational database (Oracle SQL and PL/SQL)](#2-relational-database-oracle-sql-and-plsql)
  - [3. Network analytics and dashboard](#3-network-analytics-and-dashboard)
  - [4. Research lab: forecasting the future](#4-research-lab-forecasting-the-future)
  - [5. The world: an atlas of science](#5-the-world-an-atlas-of-science)
- [Atlas of world science (web app)](#atlas-of-world-science-web-app)
- [Verifiable data (Merkle provenance)](#verifiable-data-merkle-provenance)
- [Testing](#testing)
- [Repository structure](#repository-structure)
- [Running on Oracle Live SQL](#running-on-oracle-live-sql)
- [Limitations](#limitations)
- [Roadmap](#roadmap)
- [Citing ScholarScope](#citing-scholarscope)
- [License and ownership](#license-and-ownership)
- [Author](#author)

---

## What ScholarScope does

ScholarScope is a complete data-management and data-science pipeline built on
[OpenAlex](https://openalex.org), the open catalogue of the world's scholarly works. It starts
from four researchers of the University of Naples Federico II and scales up to every country
in the world.

| Question | How ScholarScope answers it |
|---|---|
| **What did a group of researchers publish, with whom, and how is it cited?** | A crawler collects the data and a constrained Oracle schema stores it. 41 SQL queries and PL/SQL objects then query it. |
| **How is the group connected?** | A network analysis of the co-authorship graph finds the communities, the brokers and the shortest paths. |
| **Who will collaborate next? How many citations will a paper get?** | Link prediction and citation forecasting. Both are validated **out of time** and checked against what really happened in 2026. |
| **How is world science organised, and where is it going?** | Output of about 200 countries from 2000 to 2025, and the international co-authorship network. A gravity model forecasts every partnership to 2027. |
| **Can this work for anyone?** | A web app, the *Atlas of world science*, predicts the next collaborators of **any researcher** indexed by OpenAlex. It measures its own accuracy on that person first. |
| **Can the data be trusted?** | Every record is covered by a Merkle tree (RFC 6962). Its root is stored inside the database. |

---

## Key results

<table>
<tr><td width="50%" valign="top">

**The world**

- **China overtook the United States in 2025.** China went from 3% to **18%** of the world's papers since 2000; the United States went from 33% to **16%**.
- Every partnership is counted twice, once from each country's side. **All 9,360 country pairs agree exactly.**
- A **gravity law** holds in SQL: joint papers correlate at **0.60** with the size of the two countries (log scale).
- The **gravity model** forecasts every partnership two years ahead. On 2025, a year it never saw, its error is **12.5%**, against 16.1% for the best simple rule. On 2024 it ties the linear trend (13.1%).

</td><td width="50%" valign="top">

**The research group**

- The model was trained only on data up to 2025. **3 of its top 10 predicted collaborations really happened in 2026**; a random ranking would get 0.03.
- On the 2026 hold-out year, its average precision is **20.6× random** (AUC 0.865, 35,899 candidate pairs).
- A new **time-decayed Adamic-Adar** score beats the classic one. The 95% bootstrap interval of the gain is above zero.
- Citation forecasts are compared with honest baselines. The naive rule wins on single papers; the Poisson GLM is unbiased on totals (+0.2% in 2025).

</td></tr>
</table>

<p align="center">
<img src="analytics/figures/world_share.png" alt="Share of world output of the six largest producers, 2000-2025" width="49%">
<img src="analytics/figures/linkpred_lift.png" alt="Link prediction: average precision divided by random" width="49%">
</p>

---

## Architecture

```mermaid
flowchart LR
    A[OpenAlex REST API] --> B[crawler/crawler.py<br/>researchers, papers, citations]
    A --> C[world/crawl_world.py<br/>615 server-side counts]
    B --> D[(data/dataset.json)]
    C --> E[(world/data/world.json)]
    D --> F[build_sql.py] --> G[(Oracle schema<br/>01-04 SQL, PL/SQL)]
    E --> H[build_world_sql.py] --> I[(World layer<br/>05-07 SQL)]
    D --> J[analytics/<br/>network + dashboard]
    D --> K[lab/<br/>link prediction, forecasting]
    E --> L[world/world_model.py<br/>gravity forecast]
    D & E --> M[provenance/merkle.py<br/>RFC 6962 roots]
    L & K --> N[webapp/<br/>Atlas of world science]
    G & I & J & K & L --> O[report/<br/>PDF report]
```

Every arrow is a script. `python run_all.py` replays the whole chain offline from the stored
data, and the tests check each step.

---

## Quick start

```bash
git clone https://github.com/amarilokmane1-code/ScholarScope.git
cd ScholarScope
pip install -r requirements.txt

python -m pytest tests -q        # 68 tests, no network and no Oracle server needed
python run_all.py                # rebuild SQL, models, figures, dashboards and the PDF report
python run_all.py --lab          # also re-run the link-prediction and forecasting experiments
```

Open the web app (no server needed; an internet connection is needed for the map library and
for live search):

```bash
# Windows
start webapp/index.html
# macOS
open webapp/index.html
# Linux
xdg-open webapp/index.html
```

Predict the next collaborators of anyone from the command line:

```bash
python lab/collab_forecast.py --names "Jure Leskovec"
```

> **About the free OpenAlex budget.** Without a key, OpenAlex gives one small daily budget to
> each network address. That is enough for two or three live researcher searches a day. For
> more, create a free key at [openalex.org/settings/api](https://openalex.org/settings/api)
> and set `OPENALEX_API_KEY` in your environment. Never commit the key.

---

## The five layers in detail

### 1. Crawling OpenAlex

`crawler/crawler.py` resolves each researcher's name to an OpenAlex author (homonyms are
resolved by productivity). It then visits their publications page by page and stores papers,
co-authors, institutions, venues and topics. A batched enrichment pass (50 ids per request)
adds the **citation links between stored papers** and the **citations received per year**.
With `--depth 1`, a breadth-first search extends the crawl to the closest co-authors, ranked by
joint papers.

```bash
python crawler/crawler.py                       # the four seed researchers
python crawler/crawler.py --enrich-only         # refresh citation links and yearly counts
python crawler/crawler.py --depth 1 --max-authors 70 --year-from 2014
```

### 2. Relational database (Oracle SQL and PL/SQL)

```mermaid
erDiagram
    RESEARCHERS ||--o{ AUTHORSHIPS : writes
    PUBLICATIONS ||--o{ AUTHORSHIPS : "written by"
    VENUES ||--o{ PUBLICATIONS : publishes
    INSTITUTIONS ||--o{ RESEARCHERS : employs
    TOPICS ||--o{ PUBLICATION_KEYWORDS : tags
    PUBLICATIONS ||--o{ PUBLICATION_KEYWORDS : has
    PUBLICATIONS ||--o{ CITES : cites
    PUBLICATIONS ||--o{ CITATIONS_BY_YEAR : "cited per year"
    COUNTRIES ||--o{ COUNTRY_OUTPUT : produces
    COUNTRIES ||--o{ COUNTRY_COLLAB : "co-signs with"
    COUNTRIES ||--o{ COUNTRY_FIELD_OUTPUT : specialises
    RESEARCH_FIELDS ||--o{ COUNTRY_FIELD_OUTPUT : "field of"
    WORLD_OUTPUT ||--o{ COUNTRY_OUTPUT : "year of"
```

| Script | Content |
|---|---|
| `sql/01_schema.sql` | 11 tables with primary, foreign, unique and CHECK constraints, plus `ON DELETE CASCADE` / `SET NULL`. Two recursive relationships (`CITES`, and co-authorship through a view). A trigger enforces one first author per paper. A citation-log trigger records changes. Also the PL/SQL function `FN_H_INDEX`, the procedure `SP_RESEARCHER_PROFILE`, indexes on the foreign keys, and the table `DATASET_SNAPSHOTS` that stores the Merkle root of the load. |
| `sql/02_data.sql` | Generated from the crawl by `crawler/build_sql.py`; quotes are escaped. |
| `sql/03_queries.sql` | Q1–Q15: selection, joins, grouping, nested and correlated subqueries, negation, outer joins, set operators, trigger and constraint demonstrations. |
| `sql/04_advanced_queries.sql` | Q16–Q29: window functions (`RANK`, `ROW_NUMBER`, `LAG`, running totals), h-index in pure SQL, recursive `WITH … CYCLE` over the co-author and citation graphs, `PIVOT`, `ROLLUP`, relational division, and PL/SQL called from SQL. |
| `sql/05_world_schema.sql` | The world layer: 6 tables. `COUNTRY_COLLAB` is stored once per pair (`CHECK (iso_a < iso_b)`), and the view `V_COLLAB_BOTH` gives both directions. |
| `sql/06_world_data.sql` | Generated by `world/build_world_sql.py`: 190 countries, 26 years, 9,346 partnership rows. |
| `sql/07_world_queries.sql` | Q30–Q41: world shares, rank shifts, the China/US crossover, `LAG` and moving averages, Salton's cosine, compound growth with `POWER`, revealed comparative advantage with nested windows, recursive hops with `CYCLE`, relational division, and the gravity law with `CORR`. |

### 3. Network analytics and dashboard

`analytics/analyze.py` builds the co-authorship graph of the case study: 91 researchers,
328 links, clustering 0.871, diameter 3, and 8 communities (modularity 0.457). It computes the
centralities and draws the figures. One finding: a single researcher bridges two communities,
with betweenness 0.50 against 0.30 for the next one. `dashboard/index.html` is an interactive
view of the network, the citation curves and a searchable table of papers.

### 4. Research lab: forecasting the future

| Experiment | Protocol | Result |
|---|---|---|
| **Who will collaborate next?** (`lab/linkpred.py`, `lab/run_linkpred.py`) | Temporal link prediction, after Liben-Nowell & Kleinberg (2007). Features: 8 graph scores (including the new **time-decayed Adamic-Adar**), topic and field similarity, same institution, activity. Logistic regression and gradient boosting are fit on 2014–18 → 2019–21 and tested on 2018–22 → 2023–25. A final check scores data up to 2025 against the papers of **2026**. | 2026 hold-out: AUC 0.865, AP 20.6× random, **3 of the top 10 hit**. Includes feature ablation and a paired bootstrap. |
| **How many citations next year?** (`lab/forecast.py`) | Per-paper yearly counts. Poisson GLM and gradient boosting (Poisson and quantile losses) are compared with naive, mean and trend baselines. The model is chosen on 2024 and tested on 2025 and on the 2026 hold-out. | No single winner: the naive rule wins MAE, the models win the ranking (Spearman 0.88), and the Poisson GLM wins totals. Forecasts for 2027 come with backtested 80% intervals. |
| **A tool for anyone** (`lab/collab_forecast.py`) | Crawls any researcher's network, **self-validates** on it, then predicts. | On Jure Leskovec's network: AUC 0.847, 11× random. |

<p align="center"><img src="analytics/figures/citation_forecast.png" alt="Citations per year and 2027 forecast" width="70%"></p>

### 5. The world: an atlas of science

Downloading eight million papers a year is impossible with a free API, so
`world/crawl_world.py` asks OpenAlex to **count on its own servers**: with
`group_by=authorships.institutions.country_code`, a single request returns the papers of every
country for a filter. **615 cached, resumable requests** give the following:

- the output and the open-access output of about 200 countries, every year from 2000 to 2025;
- the papers co-signed by each of the 40 largest producers with **every** other country, 2014–2025;
- the output of each country in each of the 26 OpenAlex fields, in 2015 and 2025.

`world/world_model.py` computes shares, growth, collaboration, the revealed comparative
advantage by field and the network brokers. It then fits a **Poisson gravity model** of joint
papers two years ahead. The model uses the past levels of the pair, the size and growth of both
countries, the growth of the pair and a same-region flag. Every feature uses only past years,
and a test checks this.

| Method | Error 2024 | Error 2025 |
|---|---:|---:|
| **Gravity model (Poisson GLM)** | 13.1% | **12.5%** |
| Linear trend | 13.1% | 16.1% |
| No change | 15.1% | 17.4% |
| Compound growth | 17.8% | 21.4% |

<sub>Weighted absolute percentage error over about 4,000 country pairs with at least 20 joint papers, forecast two years ahead on years the model never saw.</sub>

<p align="center"><img src="analytics/figures/world_forecast.png" alt="Fastest-growing partnerships, 2025 and 2027 forecast" width="80%"></p>

---

## Atlas of world science (web app)

`webapp/` is a static, server-free web application in an atlas style: a deep navy ground,
the Hanken Grotesk font, and a colour palette checked for colour-blind readers.

- **World map.** Click any country to see its output, world share, growth, open-access share,
  main partners and specialisations.
- **The shift.** Share of world output from 2000 to 2025, with an interactive crosshair.
- **Partnerships and brokers** of the world network.
- **Forecast 2027,** shown next to its out-of-time evaluation.
- **Any researcher.** Type a name and pick the right person. The engine (`webapp/engine.js`)
  reads their papers and those of their 25 closest co-authors. It tests itself first: from the
  years up to *T − 4* it predicts the last four years, and reports the average precision against
  random and the number of hits in its top 10. Then it lists the most likely **new**
  collaborators, with the people through whom they are connected, and draws the network.

The same `engine.js` runs in the browser and in Node, has its own unit tests, and produced the
bundled examples (`webapp/examples_from_lab.js`, `webapp/build_examples.js`).

---

## Verifiable data (Merkle provenance)

```bash
python provenance/merkle.py verify                     # recompute every root, compare with MANIFEST.json
python provenance/merkle.py prove works W3083961251    # print and check an inclusion proof
```

`provenance/merkle.py` builds a Merkle tree over every record (author, paper, citation link…),
exactly as RFC 6962 defines it (Certificate Transparency):
leaf = SHA-256(0x00 ‖ record), node = SHA-256(0x01 ‖ left ‖ right).

- The root, a 64-character fingerprint of the whole dataset, is stored in `data/MANIFEST.json`
  **and** in the database table `DATASET_SNAPSHOTS`.
- Changing one character of one record changes the root.
- An inclusion proof shows that one record belongs to the dataset with only log₂(n) hashes.

---

## Testing

**68 tests**, run on every push by GitHub Actions. No Oracle server is needed:
`tests/sqlite_db.py` loads the real Oracle scripts into an in-memory SQLite database and
translates the dialect on the fly.

| File | Tests | What is checked |
|---|---:|---|
| `tests/test_crawler.py` | 5 | Crawler against a simulated API: homonyms, pagination, limits, enrichment. |
| `tests/test_database.py` | 24 | The generated script is up to date; 8 constraint violations are rejected; cascades and triggers work; and the queries are cross-checked: SQL h-index = PL/SQL h-index = Python h-index, PIVOT = GROUP BY, ROLLUP total = sum of the details, recursive query = Python graph walk. |
| `tests/test_lab.py` | 20 | Merkle roots, tamper detection, proofs for every record and tree shape. **Anti-leakage:** future data is deleted and the features must not change. |
| `tests/test_world.py` | 19 | Both sides of every partnership agree; world constraints; the 12 world queries are cross-checked with Python (breadth-first search, division, NumPy correlation); gravity anti-leakage; the web-app data; the JavaScript engine. |

```bash
python -m pytest tests -v
node webapp/test_engine.js
```

---

## Repository structure

```text
ScholarScope/
├── crawler/            OpenAlex crawler (BFS, pagination, enrichment) and SQL generator
├── data/               crawled dataset of the case study + MANIFEST.json (Merkle roots)
├── sql/                00_drop … 07_world_queries: Oracle schema, data, 41 queries, PL/SQL
├── analytics/          network analysis, figures (analytics/figures/)
├── dashboard/          interactive dashboard of the case study
├── lab/                link prediction, citation forecasting, collab_forecast.py, results
├── provenance/         Merkle tree (RFC 6962): build, verify, prove
├── world/              world crawler, gravity model, figures, world SQL generator
├── webapp/             Atlas of world science: index.html, app.js, engine.js, data/
├── report/             PDF report generator, fonts, Project_Report.pdf (28 pages)
├── tests/              SQLite harness and the 68 tests
├── run_all.py          rebuilds everything in one command
├── LICENSE  NOTICE     Apache License 2.0 and attribution notice
├── CITATION.cff        how to cite this work
└── SECURITY.md         security policy
```

---

## Running on Oracle Live SQL

Open a SQL worksheet on [livesql.oracle.com](https://livesql.oracle.com) and run the scripts
in order:

1. **Publications layer:** `sql/01_schema.sql`, then `sql/02_data.sql`, `sql/03_queries.sql` and `sql/04_advanced_queries.sql`.
   Query Q13 updates a citation count, so reload the data first if you want the exact results
   of Q16–Q29.
2. **World layer:** `sql/05_world_schema.sql`, then `sql/06_world_data.sql` and `sql/07_world_queries.sql`.
   The data script has about 16,500 rows; if the worksheet is slow, run it in parts.

To start again from scratch, run `sql/00_drop.sql` first.

---

## Limitations

- **Coverage of the source.** OpenAlex assigns countries through institutions, so papers
  without an affiliation are not counted and coverage differs between countries and fields.
  Sudden steps in some series most likely come from changes in OpenAlex's institution linking,
  not from real changes in output.
- **Scope of the network.** The world network contains the pairs that involve the 40 largest
  producers. Shares count co-signed papers once per country, by design.
- **Sampling of the researcher tools.** Without an API key, the researcher tools read at most
  200 recent papers per person, so the collected sample favours successful papers. Name
  homonyms are possible.
- **Uncertainty.** Rankings are not calibrated probabilities. For a single researcher, the
  self-test has only a few new collaborators to check, so its score is uncertain. The app shows
  this.

## Roadmap

- [ ] Score the 2027 forecasts against reality when 2027 is fully indexed.
- [ ] Extend the world network beyond the 40 largest producers (with an API key).
- [ ] Calibrated collaboration probabilities.
- [ ] Topic trends over time and field-level collaboration networks.

---

## Citing ScholarScope

If you use ScholarScope in academic work, please cite it. GitHub shows a **"Cite this
repository"** button generated from [`CITATION.cff`](CITATION.cff).

```bibtex
@software{amari_scholarscope_2026,
  author  = {Amari, Lokmane},
  title   = {ScholarScope: from four researchers to the whole world},
  year    = {2026},
  version = {4.0.0},
  url     = {https://github.com/amarilokmane1-code/ScholarScope},
  license = {Apache-2.0}
}
```

## License and ownership

**Copyright © 2026 Lokmane AMARI.** ScholarScope is the original work of its author and is
released under the [Apache License 2.0](LICENSE):

- ✅ Anyone may use, study, modify and share the code, including commercially.
- 📌 They **must keep the copyright notice, the [LICENSE](LICENSE) and the [NOTICE](NOTICE)
  file** that credits the author, and must state the changes they made.
- 🚫 The license grants no right to use the author's name to endorse derived products.

Third-party data and assets keep their own licenses, listed in [NOTICE](NOTICE): OpenAlex
data (CC0), country metadata (ODbL), map outlines (ISC / Natural Earth) and the Hanken
Grotesk font (SIL OFL).

## Author

**Lokmane AMARI** — Master in Data Science, Naples
GitHub: [@amarilokmane1-code](https://github.com/amarilokmane1-code)

<sub>Built as the final project of *Fundamentals of Programming and Data Management*, then
extended into a research tool.</sub>
