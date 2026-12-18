"""
Author: Lokmane AMARI
Builds report/Project_Report.pdf (run: python report/build_report.py)."""
import json, re, sys
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
                                KeepTogether, Preformatted, CondPageBreak, PageBreak)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.graphics.shapes import Drawing, Rect, Polygon, Line, String
from reportlab.platypus import Image

ROOT = Path(__file__).resolve().parent.parent
FD = "/usr/share/fonts/truetype/dejavu/"
if not Path(FD, "DejaVuSerif.ttf").exists():          # Windows / macOS: fonts bundled with matplotlib
    import matplotlib
    FD = str(Path(matplotlib.__file__).parent / "mpl-data" / "fonts" / "ttf") + "/"
pdfmetrics.registerFont(TTFont("DVM", FD + "DejaVuSansMono.ttf"))
HK = ROOT / "report" / "fonts"                      # Hanken Grotesk (SIL Open Font License)
for n, f in [("DV", "Regular"), ("DVB", "SemiBold"), ("DVI", "Italic"), ("DVBI", "Bold"),
             ("HKL", "Light"), ("HKB", "Bold")]:
    pdfmetrics.registerFont(TTFont(n, str(HK / f"HankenGrotesk-{f}.ttf")))
registerFontFamily("DV", normal="DV", bold="DVB", italic="DVI", boldItalic="DVBI")

NAVY = colors.HexColor("#0a2540"); BLUE = colors.HexColor("#1d5fa8")
ORANGE = colors.HexColor("#ff5c8a"); GREY = colors.HexColor("#f2f5f9")
DGREY = colors.HexColor("#5b6b7c"); RULE = colors.HexColor("#d5dde6"); SKY = colors.HexColor("#8fd3ff")
body = ParagraphStyle("b", fontName="DV", fontSize=10, leading=14.6, spaceAfter=5, alignment=4,
                      textColor=colors.HexColor("#14202b"))
bul = ParagraphStyle("u", parent=body, leftIndent=12, bulletIndent=2, spaceAfter=2, alignment=0)
h1 = ParagraphStyle("h1", fontName="HKL", fontSize=21, leading=25, textColor=NAVY,
                    spaceBefore=14, spaceAfter=8, keepWithNext=1)
h2 = ParagraphStyle("h2", fontName="DVB", fontSize=11.5, leading=15, textColor=BLUE,
                    spaceBefore=8, spaceAfter=3, keepWithNext=1)
cell = ParagraphStyle("c", fontName="DV", fontSize=7.8, leading=9.8)
cellb = ParagraphStyle("cb", parent=cell, fontName="DVB", textColor=colors.white)
code = ParagraphStyle("code", fontName="DVM", fontSize=7.6, leading=9.6)
cap = ParagraphStyle("cap", parent=body, fontSize=8.3, textColor=DGREY, alignment=1)

W = A4[0] - 4 * cm
S = []
P = lambda t, st=body: S.append(Paragraph(t, st))
H1 = lambda t: S.append(Paragraph(t, h1))
H2 = lambda t: S.append(Paragraph(t, h2))


def B(items):
    for i in items:
        S.append(Paragraph(i, bul, bulletText="•"))


def CODE(t):
    tb = Table([[Preformatted(t.strip("\n"), code)]], colWidths=[W])
    tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), GREY),
                            ("LINEBEFORE", (0, 0), (0, -1), 2, BLUE),
                            ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 5),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    S.append(tb); S.append(Spacer(1, 5))


TSTYLE = lambda head: ([("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                        ("LEFTPADDING", (0, 0), (-1, -1), 5)] +
                       ([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("LINEBELOW", (0, 0), (-1, 0), 0, NAVY),
                         ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GREY])] if head else []))


def TBL(rows, widths, head=True):
    data = [[Paragraph(str(c), cellb if (head and i == 0) else cell) for c in r]
            for i, r in enumerate(rows)]
    tb = Table(data, colWidths=[w * W for w in widths], repeatRows=1 if head else 0)
    tb.setStyle(TableStyle(TSTYLE(head)))
    S.append(tb); S.append(Spacer(1, 6))


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------------------------------------------------------- diagrams
def ent(d, x, y, w, h, name, attrs):
    d.add(Rect(x, y, w, h, fillColor=colors.white, strokeColor=NAVY, strokeWidth=1))
    d.add(String(x + w / 2, y + h - 11, name, fontName="DVB", fontSize=7.6, textAnchor="middle",
                 fillColor=NAVY))
    d.add(Line(x + 3, y + h - 15, x + w - 3, y + h - 15, strokeColor=NAVY, strokeWidth=0.4))
    yy = y + h - 24
    for a in attrs:
        d.add(String(x + 5, yy, a, fontName="DV", fontSize=6.3)); yy -= 8


def rel(d, cx, cy, name, hw=38, hh=14):
    d.add(Polygon([cx - hw, cy, cx, cy + hh, cx + hw, cy, cx, cy - hh],
                  fillColor=colors.white, strokeColor=ORANGE, strokeWidth=1))
    d.add(String(cx, cy - 2.5, name, fontName="DVB", fontSize=6.1, textAnchor="middle",
                 fillColor=colors.black))


def ln(d, a, b, c, e):
    d.add(Line(a, b, c, e, strokeColor=colors.black, strokeWidth=0.8))


def lab(d, x, y, t, anchor="start", col=colors.black, font="DVB", fs=6.4):
    d.add(String(x, y, t, fontName=font, fontSize=fs, fillColor=col, textAnchor=anchor))


def er_diagram():
    """ER schema of the project."""
    d = Drawing(W, 330)
    # v2: CITES, ring relationship on PUBLICATION (citing / cited roles)
    ln(d, 340, 280, 340, 305); ln(d, 340, 305, 338, 305)
    ln(d, 402, 305, 404, 305); ln(d, 404, 305, 404, 280)
    rel(d, 370, 305, "CITES", hw=32)
    lab(d, 300, 290, "citing (0,N)", fs=6); lab(d, 408, 290, "cited (0,N)", fs=6)
    # RESEARCHER (left) - AUTHORSHIP - PUBLICATION (centre-right)
    ln(d, 105, 222, 205, 222); ln(d, 285, 222, 320, 222)
    ln(d, 245, 208, 245, 160)                                  # to INSTITUTION
    ln(d, 52, 190, 52, 146); ln(d, 52, 118, 52, 105); ln(d, 52, 105, 190, 105)  # LAST_AFFIL
    ln(d, 370, 190, 370, 146); ln(d, 370, 118, 370, 95)        # PUBLISHED_IN
    ln(d, 420, 222, 445, 222); ln(d, 445, 222, 445, 146); ln(d, 445, 118, 445, 95)  # ABOUT
    ent(d, 0, 190, 105, 82, "RESEARCHER", ["● researcher_id", "full_name", "orcid (0,1)",
                                            "works_count, cited_by", "h_index, i10_index",
                                            "is_seed"])
    rel(d, 245, 222, "AUTHORSHIP", hw=40)
    lab(d, 245, 240, "position", anchor="middle", col=colors.black, font="DVI")
    lab(d, 108, 226, "(0,N)"); lab(d, 318, 226, "(1,N)", anchor="end")
    ent(d, 320, 190, 100, 90, "PUBLICATION", ["● publication_id", "title, pub_date",
                                               "pub_year (derived)", "pub_type, doi (0,1)",
                                               "cited_by_count", "keyword (0,N)",
                                               "cit_per_year (0,N)"])
    ent(d, 190, 85, 110, 75, "INSTITUTION", ["● institution_id", "name", "country_code",
                                              "inst_type"])
    lab(d, 249, 163, "(0,N)")
    rel(d, 52, 132, "LAST_AFFIL", hw=36)
    lab(d, 56, 180, "(0,1)"); lab(d, 160, 109, "(0,N)")
    rel(d, 370, 132, "PUBLISHED_IN", hw=40)
    lab(d, 374, 180, "(0,1)"); lab(d, 374, 99, "(1,N)")
    ent(d, 320, 20, 85, 75, "VENUE", ["● venue_id", "name", "venue_type", "issn", "publisher"])
    rel(d, 445, 132, "ABOUT", hw=26)
    lab(d, 449, 210, "(0,1)"); lab(d, 449, 99, "(1,N)")
    ent(d, 412, 45, 80, 50, "TOPIC", ["● topic_name", "field_name"])
    lab(d, 0, 30, "● = identifier.  AUTHORSHIP links each author to a publication;", fs=6.3,
        col=DGREY, font="DVI")
    lab(d, 0, 20, "the affiliation declared on the paper is the optional third participant (0,N).",
        fs=6.3, col=DGREY, font="DVI")
    return d


def pipeline():
    d = Drawing(W, 70)
    steps = ["OpenAlex\nREST API", "crawler.py\n(Python)", "dataset.json", "build_sql.py",
             "02_data.sql", "Oracle\nLive SQL", "queries +\nanalytics"]
    bw, gap = 58, (W - 7 * 58) / 6
    for i, s in enumerate(steps):
        x = i * (bw + gap)
        d.add(Rect(x, 15, bw, 40, fillColor=colors.white if i % 2 == 0 else
                   colors.white, strokeColor=NAVY, strokeWidth=0.8))
        lines = s.split("\n")
        for j, l in enumerate(lines):
            d.add(String(x + bw / 2, 38 - j * 9 + (len(lines) - 1) * 4, l, fontName="DVB",
                         fontSize=6.6, textAnchor="middle", fillColor=NAVY))
        if i < 6:
            ax = x + bw
            d.add(Line(ax + 2, 35, ax + gap - 3, 35, strokeColor=DGREY, strokeWidth=1))
            d.add(Polygon([ax + gap - 2, 35, ax + gap - 7, 38, ax + gap - 7, 32],
                          fillColor=DGREY, strokeColor=DGREY))
    return d


# ---------------------------------------------------------------- data
data = json.loads((ROOT / "data" / "dataset.json").read_text(encoding="utf-8"))
res = json.loads((ROOT / "tests" / "query_results.json").read_text(encoding="utf-8"))
qtext = ((ROOT / "sql" / "03_queries.sql").read_text(encoding="utf-8") + "\n" +
         (ROOT / "sql" / "04_advanced_queries.sql").read_text(encoding="utf-8") + "\n" +
         (ROOT / "sql" / "07_world_queries.sql").read_text(encoding="utf-8"))
MET = json.loads((ROOT / "analytics" / "metrics.json").read_text(encoding="utf-8"))
FIGS = ROOT / "analytics" / "figures"


def FIG(name, width_frac, caption):
    from reportlab.lib.utils import ImageReader
    iw, ih = ImageReader(str(FIGS / name)).getSize()
    w = W * width_frac
    S.append(KeepTogether([Image(str(FIGS / name), width=w, height=w * ih / iw),
                           Paragraph(caption, cap)]))
qblocks = {re.match(r"-- (Q\d+)\.", b).group(1): b.strip()
           for b in re.split(r"\n(?=-- Q\d+\.)", qtext)[1:]}

# ---------------------------------------------------------------- cover
WHITE = colors.white
S.append(Spacer(1, 0.4 * cm))
P("ScholarScope · Fundamentals of Programming and Data Management · Master in Data Science", ParagraphStyle(
    "t0", fontName="DVB", fontSize=10.5, textColor=SKY, leading=14, spaceAfter=10))
P("From four researchers<br/>to the whole world", ParagraphStyle(
    "t1", fontName="HKL", fontSize=36, leading=40, textColor=WHITE, spaceAfter=10))
P("Crawling, modelling, querying and forecasting the world's research publications",
  ParagraphStyle("t2", fontName="DV", fontSize=13.5, textColor=colors.HexColor("#c9d9ea"), leading=18))
S.append(Spacer(1, 13.9 * cm))
P("<b>Lokmane AMARI</b> · individual project<br/>"
  "Final report, v4 (world edition) · 18 December 2026", ParagraphStyle(
    "au", fontName="DV", fontSize=11, leading=17, textColor=WHITE, spaceAfter=8))
P("Deliverables: this report and the source code – OpenAlex crawlers, Oracle SQL and PL/SQL "
  "scripts, network analytics, forecasting models, the <i>Atlas of world science</i> web app and "
  "an automated test suite.", ParagraphStyle("au2", fontName="DV", fontSize=9.5, leading=13.5,
                                             textColor=colors.HexColor("#a9c2dc")))
S.append(PageBreak())

# ---------------------------------------------------------------- 1
H1("1. Introduction and objectives")
P("The goal of the project is to design and develop a small but complete data-management "
  "pipeline that (1) collects information about researchers' publications from the web, "
  "(2) defines a data model to store it, (3) implements that model in a relational DBMS "
  "(Oracle, through <b>Oracle Live SQL</b>) and (4) demonstrates, through SQL queries, how the "
  "database can be used to answer questions about research activity. The extended edition (v2) "
  "adds (5) citation links between papers and yearly citation counts, (6) advanced SQL and PL/SQL "
  "(window functions, recursive queries, PIVOT/ROLLUP, stored function and procedure), (7) a "
  "network analysis of the co-authorship graph with an interactive dashboard and (8) an automated "
  "pytest suite. The world edition (v4), finally, (12) applies the whole pipeline to every "
  "country of the world: 26 years of output, the international co-authorship network, six new "
  "tables and twelve queries, a gravity model that forecasts every partnership to 2027 and an "
  "interactive atlas in which anyone can search any researcher. The research edition (v3) went first: (9) it predicts the future of the "
  "group, i.e. who will collaborate next and how many citations papers will receive, with "
  "models validated on years they never saw and checked against 2026, (10) it makes the "
  "dataset verifiable with a Merkle tree whose root is stored in the database, and (11) it "
  "packages the method as a tool that works for any researcher.")
P("<b>Highlights.</b>", ParagraphStyle("hl", parent=body, spaceAfter=1))
_lp = json.loads((ROOT / "lab" / "results" / "linkpred.json").read_text(encoding="utf-8"))
_p = _lp["prospective_2026"]
B([f"<b>{_p['hits_top']['10']} of the 10 collaborations ranked first</b> by the model, using data "
   f"up to 2025 only, really happened in 2026 (random ranking: {10 * _p['random']['ap']:.2f}); "
   f"average precision {_p['logistic']['ap'] / _p['random']['ap']:.0f}x random.",
   "A <b>time-decayed Adamic-Adar</b> score beats the classic one on the backtest and in 2026 "
   "(on the backtest the bootstrap 95% CI of the gain is above zero): recent collaborations "
   "predict the future better.",
   "Citation forecasts with honest baselines: the naive model wins on single papers, the Poisson "
   "model on totals; 2027 forecasts with backtested 80% intervals.",
   "Every record of the data is covered by a Merkle root stored in the database; 68 automated "
   "tests, including anti-leakage tests.",
   "<b>The world (v4):</b> China overtook the United States in 2025; all 9,360 country pairs "
   "counted from both sides agree exactly; a gravity model forecasts every partnership to 2027 and "
   "beats simple rules on 2025; the Atlas web app predicts the next collaborators of any researcher "
   "after testing itself."])
P("The project was carried out individually. As a case study we chose four researchers of the University of Naples Federico II working on "
  "databases, data analytics and AI: <b>Vincenzo Moscato</b>, <b>Antonio Picariello</b>, "
  "<b>Giancarlo Sperlì</b> and <b>Flora Amato</b>. The list of researchers is a parameter of the "
  "crawler and can be changed without touching the code.")
S.append(pipeline())
P("Figure 1 – Overall architecture of the project.", cap)

# ---------------------------------------------------------------- 2
H1("2. Data collection by web crawling")
H2("2.1 Choice of the source")
P("We first considered <b>dblp</b>, but its pages are protected by a bot-protection page "
  "(proof-of-work challenge) that blocks automated clients. We therefore used <b>OpenAlex</b> "
  "(api.openalex.org), an open catalogue of scholarly works that explicitly allows programmatic "
  "access through a REST interface returning JSON, and that links works, authors, institutions, "
  "venues and topics with stable identifiers. Being identifiers stable, they are directly reusable "
  "as primary keys.")
H2("2.2 Crawling algorithm (crawler/crawler.py)")
B(["<b>Seed resolution</b> – each researcher name is searched on <font face='DVM'>/authors</font>; "
   "among homonyms the profile with the most works is selected.",
   "<b>Profile visit</b> – <font face='DVM'>/authors/{id}</font> gives ORCID, number of works, "
   "citations, h-index, i10-index and last known institution.",
   "<b>Publication pages</b> – <font face='DVM'>/works?filter=author.id:…</font> restricted to "
   "articles and book chapters published in 2019-2025, sorted by citations and visited page by "
   "page with <b>cursor pagination</b> (up to 25 works per researcher by default).",
   "<b>Extraction</b> – for every work: title, date, type, DOI, citations, venue, primary topic and "
   "field, keywords and every authorship (author, position, declared affiliation).",
   "<b>Breadth-first extension</b> (option <font face='DVM'>--depth 1</font>) – the co-authors found "
   "are put in a queue and visited in turn, i.e. a BFS over the co-authorship graph.",
   "<b>Enrichment pass (v2)</b> – a second pass asks OpenAlex, for all the collected works at "
   "once, their <i>referenced_works</i> and <i>counts_by_year</i>. Requests are <b>batched</b> with the "
   "OR filter <font face='DVM'>openalex:W1|W2|…</font> (50 ids per call: 2 calls instead of 54). "
   "Only references whose both ends are in the database are kept, so they can become foreign keys. "
   "Option <font face='DVM'>--enrich-only</font> enriches an existing dataset without crawling again.",
   "<b>Politeness and robustness</b> – identifying User-Agent and contact e-mail, a delay between "
   "requests, retries with exponential back-off on errors or HTTP 429, de-duplication of works "
   "already visited (a paper co-authored by two seeds is stored once)."])
CODE("""$ python crawler/crawler.py --per-author 25          # crawl -> data/dataset.json
$ python crawler/crawler.py --enrich-only             # v2: add citations links / per year
$ python crawler/build_sql.py                         # dataset.json -> sql/02_data.sql""")
H2("2.3 Collected data")
n_auth = sum(len(w[9]) for w in data["works"].values())
n_kw = sum(len([k for k in w[8].split('|') if k]) for w in data["works"].values())
TBL([["Object", "Count", "Object", "Count"],
     ["Seed researchers", len(data["seed"]), "Publications", len(data["works"])],
     ["Researchers (all co-authors)", len(data["authors"]), "Authorships", n_auth],
     ["Institutions", len(data["inst"]), "Venues", len(data["src"])],
     ["Topics", len({w[6] for w in data["works"].values()}), "Keywords (pairs)", n_kw],
     ["Citation links inside the set (v2)", len(data.get("cites", [])),
      "Yearly citation counts (v2)", sum(len(v) for v in data.get("cby", {}).values())]],
    [0.33, 0.17, 0.33, 0.17])
P("The crawl was run on 18 December 2026. The raw result is stored in "
  "<font face='DVM'>data/dataset.json</font>, so the database can be rebuilt without crawling again.")

# ---------------------------------------------------------------- 3
H1("3. Data model")
H2("3.1 Conceptual design (Entity-Relationship)")
P("From the collected information we identified five entities and five relationships "
  "(CITES was added in v2):")
S.append(er_diagram())
P("Figure 2 – ER schema.", cap)
B(["<b>AUTHORSHIP</b> is a many-to-many relationship: a researcher writes several publications and a "
   "publication has one or more authors (1,N). Its attribute <i>position</i> (first, middle, last) "
   "depends on the pair researcher-publication, so it belongs to the relationship, not to an entity. "
   "The affiliation declared on the paper may differ from the current one, so it is linked to the "
   "authorship and not to the researcher.",
   "<b>LAST_AFFIL</b> (0,1)-(0,N): the current institution of a researcher, when known.",
   "<b>PUBLISHED_IN</b> and <b>ABOUT</b> are one-to-many: a publication appears in at most one venue "
   "and has at most one primary topic.",
   "<b>CITES</b> (v2) is a <b>recursive (ring) N:M relationship</b> on PUBLICATION with two roles, "
   "<i>citing</i> and <i>cited</i>: a paper cites several papers and is cited by several papers.",
   "<b>keyword</b> is a multivalued attribute (0,N) and <b>pub_year</b> a derived attribute; "
   "<b>cit_per_year</b> (v2) is a multivalued <i>composite</i> attribute (year, number of citations).",
   "Identifiers are the OpenAlex ids (short, stable, never null); DOI and ORCID are alternative "
   "keys but can be missing, so they are declared UNIQUE and not used as primary keys."])
H2("3.2 Logical design (relational schema)")
P("Translation rules applied: each entity becomes a table; the N:M relationship AUTHORSHIP becomes a "
  "table whose key is the pair of identifiers; the 1:N relationships are merged into the table of "
  "the entity on the (x,1) side as a foreign key; the multivalued attribute becomes a separate table; "
  "the derived year becomes an Oracle virtual column.")
CODE("""INSTITUTIONS (institution_id, name, country_code, inst_type)
TOPICS       (topic_name, field_name)
VENUES       (venue_id, name, venue_type, issn, publisher)
RESEARCHERS  (researcher_id, full_name, orcid, works_count, cited_by_count, h_index,
              i10_index, institution_id: INSTITUTIONS, is_seed)
PUBLICATIONS (publication_id, title, pub_date, pub_year, pub_type, doi, cited_by_count,
              venue_id: VENUES, topic_name: TOPICS)
PUBLICATION_KEYWORDS (publication_id: PUBLICATIONS, keyword)
AUTHORSHIPS  (publication_id: PUBLICATIONS, researcher_id: RESEARCHERS, author_position,
              institution_id: INSTITUTIONS)
CITATION_LOG (log_id, publication_id: PUBLICATIONS, old_count, new_count, changed_on)
CITES        (citing_id: PUBLICATIONS, cited_id: PUBLICATIONS)                      -- v2
CITATIONS_BY_YEAR (publication_id: PUBLICATIONS, cit_year, n_citations)             -- v2""")
P("Primary keys are the first attribute(s) of each table (for the last two association tables, "
  "the pair). The ring relationship CITES becomes a table with two foreign keys to the same "
  "table (one per role) and the composite multivalued attribute a table keyed by (publication, "
  "year). The schema is in third normal form: venue, topic and institution data are stored "
  "once and referenced by foreign keys, which removes the redundancy of the raw JSON.")

# ---------------------------------------------------------------- 4
H1("4. Implementation in Oracle Live SQL")
TBL([["Script", "Content"],
     ["sql/00_drop.sql", "Drops all objects (only to restart from scratch)."],
     ["sql/01_schema.sql", "10 tables with all constraints, 5 indexes, 2 triggers, 2 views, "
      "1 PL/SQL function, 1 PL/SQL procedure."],
     ["sql/02_data.sql", f"{sum(1 for _ in open(ROOT/'sql'/'02_data.sql', encoding='utf-8') if _.startswith('INSERT'))} INSERT "
      "statements generated from the crawl (parents before children)."],
     ["sql/03_queries.sql", "15 demonstration queries and integrity tests (Q1-Q15)."],
     ["sql/04_advanced_queries.sql", "v2: 14 advanced queries (Q16-Q29): window functions, "
      "recursive WITH, PIVOT, ROLLUP, division, PL/SQL."]], [0.3, 0.7])
P("<b>Integrity constraints.</b> Domain constraints with CHECK (citations ≥ 0, author_position ∈ "
  "{first, middle, last}, publication and venue types, is_seed ∈ {Y, N}); NOT NULL on mandatory "
  "attributes; UNIQUE on DOI and ORCID; referential integrity on every foreign key with policies "
  "chosen according to the meaning: <b>ON DELETE CASCADE</b> for the association tables (an "
  "authorship or a keyword has no meaning without its publication) and <b>ON DELETE SET NULL</b> for "
  "optional links (deleting a venue keeps its publications).")
P("<b>Triggers (ECA rules).</b> <font face='DVM'>TRG_CITATION_LOG</font> (AFTER UPDATE OF "
  "cited_by_count, row level) archives old and new citation counts each time a new crawl updates them. "
  "<font face='DVM'>TRG_ONE_FIRST_AUTHOR</font> (BEFORE INSERT, row level) rejects a second first "
  "author for the same publication with RAISE_APPLICATION_ERROR. <b>View.</b> "
  "<font face='DVM'>V_PUBLICATION_DETAILS</font> (external schema) joins each publication with its "
  "venue, topic and first author through outer joins.")
CODE("""CREATE OR REPLACE TRIGGER TRG_CITATION_LOG
AFTER UPDATE OF cited_by_count ON PUBLICATIONS
FOR EACH ROW
WHEN (NEW.cited_by_count <> OLD.cited_by_count)
BEGIN
    INSERT INTO CITATION_LOG (publication_id, old_count, new_count)
    VALUES (:OLD.publication_id, :OLD.cited_by_count, :NEW.cited_by_count);
END;""")
P("<b>Physical design (v2).</b> Oracle indexes primary keys automatically but not foreign keys. "
  "Five B-tree indexes are created on the foreign-key columns used by the joins "
  "(AUTHORSHIPS.researcher_id, AUTHORSHIPS.institution_id, PUBLICATIONS.venue_id, "
  "PUBLICATIONS.topic_name, CITES.cited_id); besides speeding up the joins, they avoid locking the "
  "whole child table when a parent row is deleted with ON DELETE CASCADE.")
P("<b>Second view (v2).</b> <font face='DVM'>V_COAUTHOR_EDGES</font> derives the co-authorship "
  "<i>graph</i> from AUTHORSHIPS (self-join): one directed edge per pair of co-authors, weighted by "
  "the number of joint papers. It is reused by the recursive query Q20, by the procedure and by the "
  "Python network analysis, so the graph is defined once, inside the DBMS.")
P("<b>PL/SQL (v2).</b> The stored function <font face='DVM'>FN_H_INDEX</font> computes the h-index "
  "of a researcher on the stored papers with a cursor FOR loop; the procedure "
  "<font face='DVM'>SP_RESEARCHER_PROFILE</font> prints a profile with DBMS_OUTPUT, using %TYPE "
  "anchored variables, SELECT INTO, an explicit parametric cursor and the exception handlers "
  "NO_DATA_FOUND and TOO_MANY_ROWS.")
CODE("""CREATE OR REPLACE FUNCTION FN_H_INDEX (p_researcher_id IN VARCHAR2) RETURN NUMBER IS
    v_h NUMBER := 0;
BEGIN
    FOR rec IN (SELECT p.cited_by_count
                FROM   PUBLICATIONS p JOIN AUTHORSHIPS a ON a.publication_id = p.publication_id
                WHERE  a.researcher_id = p_researcher_id
                ORDER  BY p.cited_by_count DESC) LOOP
        EXIT WHEN rec.cited_by_count < v_h + 1;
        v_h := v_h + 1;
    END LOOP;
    RETURN v_h;
END;""")
P("<b>How to run.</b> In Oracle Live SQL open a SQL Worksheet, paste and run "
  "<font face='DVM'>01_schema.sql</font>, then <font face='DVM'>02_data.sql</font> (it can be split "
  "in parts if the worksheet is slow), then the queries of <font face='DVM'>03_queries.sql</font> and, "
  "on a fresh load, <font face='DVM'>04_advanced_queries.sql</font>.")

# ---------------------------------------------------------------- 5
H1("5. Queries and results")
H2("5.1 Core queries (sql/03_queries.sql)")
P("The queries cover the main constructs of SQL: selection/projection, joins, grouping, nested and "
  "correlated queries, negation, outer joins, set operators, views and triggers. Results below come "
  "from the automated run of the scripts on the collected data (first rows shown).")

QDESC = {
    "Q1": "10 most cited publications since 2022 (selection, ORDER BY, FETCH FIRST)",
    "Q2": "Publications and citations per seed researcher (JOIN, GROUP BY, aggregates)",
    "Q3": "Venues with at least 3 papers (GROUP BY + HAVING)",
    "Q4": "Joint papers between seed researchers (self-join on AUTHORSHIPS)",
    "Q5": "Most cited publication (nested query with >= ALL)",
    "Q6": "Co-authors of V. Moscato who never wrote with F. Amato (NOT EXISTS)",
    "Q7": "Papers above the average of their field (correlated subquery)",
    "Q8": "Authorships per institution (LEFT OUTER JOIN)",
    "Q9": "International collaborations (EXISTS)",
    "Q10": "Topics shared by V. Moscato and F. Amato (INTERSECT)",
    "Q11": "Most frequent keywords (multivalued attribute table)",
    "Q12": "Papers and citations per field (query on the VIEW)",
    "Q13": "Trigger TRG_CITATION_LOG after a citation update",
    "Q14": "Trigger TRG_ONE_FIRST_AUTHOR rejects a second first author",
    "Q15": "Referential integrity rejects an unknown researcher",
}
QADV = {
    "Q16": "Top-3 papers of each seed researcher (RANK() OVER PARTITION BY)",
    "Q17": "h-index computed in pure SQL (ROW_NUMBER) vs OpenAlex h-index",
    "Q18": "Yearly and cumulative citations per seed (SUM ... OVER ORDER BY)",
    "Q19": "Year-over-year growth of citations (LAG)",
    "Q20": "Degrees of separation from V. Moscato (recursive WITH + CYCLE)",
    "Q21": "Transitive influence of a paper on the citation graph (recursive WITH)",
    "Q22": "Papers and citations per field with sub-totals (ROLLUP + GROUPING)",
    "Q23": "Papers per seed and per year (PIVOT)",
    "Q24": "Researchers active in every year 2020-2024 (relational division)",
    "Q25": "Share of internal citations that are self-citations (CASE + EXISTS)",
    "Q26": "Data-quality check: citations going back in time (join on CITES)",
    "Q27": "Best-connected co-authors (DENSE_RANK on the graph view)",
    "Q28": "PL/SQL function FN_H_INDEX called from SQL",
    "Q29": "PL/SQL procedure SP_RESEARCHER_PROFILE (DBMS_OUTPUT)",
}
SHOW_SQL = {"Q2", "Q4", "Q6", "Q7", "Q10", "Q17", "Q20", "Q21", "Q23", "Q24"}
MAXR = {"Q6": 6, "Q7": 6, "Q8": 8, "Q9": 5, "Q12": 6, "Q16": 6, "Q18": 7, "Q21": 5, "Q27": 6}
WIDTHS = {"Q16": [0.2, 0.06, 0.56, 0.18], "Q21": [0.62, 0.2, 0.18],
          "Q17": [0.34, 0.22, 0.22, 0.22], "Q18": [0.4, 0.15, 0.25, 0.2],
          "Q27": [0.38, 0.18, 0.26, 0.18], "Q23": [0.23] + [0.11] * 7,
          "Q26": [0.35, 0.15, 0.35, 0.15], "Q22": [0.5, 0.2, 0.15, 0.15]}
EMPTY_NOTE = {"Q26": "No rows: no citation goes back in time, so the dates of the collection "
                     "are consistent with its citation links."}


def render_query(q, desc):
    fl = [Paragraph(f"{q}. {desc}", h2)]
    if q in SHOW_SQL:
        sql = "\n".join(l for l in qblocks[q].splitlines() if not l.startswith("--"))
        t = Table([[Preformatted(sql, code)]], colWidths=[W])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), GREY),
                               ("LINEBEFORE", (0, 0), (0, -1), 2, BLUE),
                               ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
        fl += [t, Spacer(1, 3)]
    r = res[q]
    rows = r["rows"]
    if q == "Q22":                      # show the sub-total lines only
        rows = [x for x in rows if x[1] == "(subtotal)"]
    rows = rows[:MAXR.get(q, 12)]
    if q == "Q14":
        rows = [["ORA-20001: This publication already has a first author"]]
        cols = ["result (error raised by the trigger)"]
    elif q == "Q15":
        rows = [["ORA-02291: integrity constraint (FK_AU_RES) violated - parent key not found"]]
        cols = ["result (expected Oracle error)"]
    else:
        cols = r["cols"]
    ncol = len(cols)
    if q in WIDTHS:
        widths = WIDTHS[q]
    elif ncol == 1:
        widths = [1.0]
    elif ncol >= 5:
        widths = [1.0 / ncol] * ncol
    else:
        first = 0.62 if ncol <= 3 else 0.5
        widths = [first] + [(1 - first) / (ncol - 1)] * (ncol - 1)
    data_rows = [[esc(c) for c in cols]] + [["–" if v is None else esc(v) for v in row] for row in rows]
    t = Table([[Paragraph(str(c), cellb if i == 0 else cell) for c in rr]
               for i, rr in enumerate(data_rows)], colWidths=[w * W for w in widths])
    t.setStyle(TableStyle(TSTYLE(True)))
    fl.append(t)
    if q == "Q22":
        fl.append(Paragraph("Sub-total lines shown; the detail lines (field, type) are omitted.", cap))
    elif len(r["rows"]) > len(rows) and q not in ("Q14", "Q15"):
        fl.append(Paragraph(f"… {len(r['rows'])} rows in total.", cap))
    if not r["rows"] and q in EMPTY_NOTE:
        fl.append(Paragraph(EMPTY_NOTE[q], cap))
    fl.append(Spacer(1, 4))
    S.append(KeepTogether(fl))


for q, desc in QDESC.items():
    render_query(q, desc)

P("<b>Reading the results.</b> Sperlì and Moscato are the most connected pair of the group (23 joint "
  "papers among the collected ones, Q4) and share most of their output; Expert Systems with "
  "Applications is by far the main venue (Q3); predictive maintenance, community detection and "
  "explainable AI are the recurring keywords (Q11); 12 of the 54 papers involve a foreign "
  "institution (Q9). Q13-Q15 show that the DBMS itself enforces the rules of the model.")

H2("5.2 Advanced analytics (sql/04_advanced_queries.sql, v2)")
P("These queries use the v2 tables and go beyond the basic constructs: analytic (window) "
  "functions, recursive queries on graphs, Oracle's PIVOT and ROLLUP operators, relational division "
  "and PL/SQL called from SQL. They run on a fresh load (before the UPDATE of Q13).")
for q, desc in QADV.items():
    render_query(q, desc)
r17 = {x[0]: x for x in res["Q17"]["rows"]}
dist = dict(res["Q20"]["rows"])
P(f"<b>Reading the results.</b> Every one of the {len(data['authors'])} researchers is at most "
  f"{max(dist)} co-authorship hops away from Vincenzo Moscato ({dist.get(1, 0)} direct co-authors, "
  f"Q20): the group is a <i>small world</i>. The h-index computed on the stored papers (Q17) is "
  f"lower than the global one because only 25 papers per seed are stored; the pure-SQL and the PL/SQL "
  f"versions (Q28) agree, which the test suite checks automatically. Citations keep growing year "
  f"after year (Q18-Q19). All the {res['Q25']['rows'][0][0]} citations inside the collection share at "
  f"least one author between the citing and the cited paper (Q25): within a group, research builds "
  f"on its own previous results. PIVOT (Q23) and GROUP BY (Q2) give the same totals, and the ROLLUP "
  f"grand total (Q22) equals the number of classified papers.")

# ---------------------------------------------------------------- 6 (v2)
H1("6. Network analysis and visual analytics (v2)")
P("The co-authorship graph defined by the view V_COAUTHOR_EDGES is loaded into Python "
  "(<font face='DVM'>analytics/analyze.py</font>, library NetworkX) to compute indicators that "
  "are impractical in SQL. Communities are found by greedy <b>modularity</b> maximisation "
  "(Clauset-Newman-Moore); <b>betweenness centrality</b> measures how often a researcher lies on "
  "the shortest path between two others.")
TBL([["Indicator", "Value", "Indicator", "Value"],
     ["Researchers (nodes)", MET["nodes"], "Co-author links (edges)", MET["edges"]],
     ["Density", MET["density"], "Average clustering", MET["avg_clustering"]],
     ["Diameter", MET["diameter"], "Average distance", MET["avg_shortest_path"]],
     ["Communities", MET["n_communities"], "Modularity", MET["modularity"]]],
    [0.33, 0.17, 0.33, 0.17])
FIG("network.png", 0.92, "Figure 3 – Co-authorship network (3 largest communities coloured, the "
    "others in grey; seed researchers ringed).")
bt = MET["top_betweenness"]
P(f"The graph is connected, very clustered ({MET['avg_clustering']}) and has a short diameter "
  f"({MET['diameter']}): the typical structure of a research group. Modularity "
  f"{MET['modularity']} indicates clearly separated communities: Moscato, Sperlì and Picariello "
  f"share the largest one, while <b>{esc(bt[0][0])}</b> leads a separate community and has by far "
  f"the highest betweenness ({bt[0][1]}, next {esc(bt[1][0])} {bt[1][1]}): this researcher is the <b>bridge</b> "
  f"that connects the other communities to the group.")
FIG("citations_per_year.png", 0.92, "Figure 4 – Citations received per year (data: table "
    "CITATIONS_BY_YEAR, query Q18).")
FIG("h_index.png", 0.92, "Figure 5 – h-index on the stored papers (Q17/Q28) and global h-index "
    "(OpenAlex).")
P("<b>Interactive dashboard.</b> <font face='DVM'>dashboard/index.html</font> (open it in any "
  "browser, no server needed) shows the same data interactively: the network (hover a node to see "
  "the researcher, click it to filter), the citation curves with a hover read-out, and a sortable, "
  "searchable table of all the publications. Its data file is generated by analyze.py from the "
  "database.")


# ---------------------------------------------------------------- 6

# ================================================================ 7 (v3)
LP = json.loads((ROOT / "lab" / "results" / "linkpred.json").read_text(encoding="utf-8"))
FC = json.loads((ROOT / "lab" / "results" / "forecast.json").read_text(encoding="utf-8"))
LAB = json.loads((ROOT / "lab" / "data" / "lab_dataset.json").read_text(encoding="utf-8"))
MAN = json.loads((ROOT / "data" / "MANIFEST.json").read_text(encoding="utf-8"))
DEMO = json.loads((ROOT / "lab" / "results" / "demo_leskovec.json").read_text(encoding="utf-8"))
sys.path.insert(0, str(ROOT / "provenance"))
import merkle as MK  # noqa: E402
RT, PR = LP["retrospective"], LP["prospective_2026"]

H1("7. Research extension (v3): predicting the future of a research group")
P("Sections 1-6 <i>describe</i> the past. This chapter asks whether the database can "
  "<b>predict</b> it, and answers with the protocol of a research paper: models are designed "
  "and trained on old years and judged only on years they never saw, every number comes with "
  "its baseline, and the forecasts are checked against what really happened in 2026. The code "
  "is in <font face='DVM'>lab/</font> and <font face='DVM'>provenance/</font>.")
H2("7.1 A larger 'lab' dataset")
P("Prediction needs history, so a second crawl (same crawler, option "
  "<font face='DVM'>--depth 1</font>) visits the 4 seeds and then their closest co-authors, "
  "ranked by number of joint papers, up to 70 researchers, 50 works each, 2014-2025. It is used "
  "only for the experiments; the Oracle database of Sections 3-5 is unchanged.")
TBL([["Object", "Count", "Object", "Count"],
     ["Researchers visited", len(LAB["researchers"]), "Publications", len(LAB["works"])],
     ["Authors (all)", len(LAB["authors"]), "Venues", len(LAB["src"])],
     ["Internal citation links", len(LAB["cites"]), "Yearly citation counts",
      sum(len(v) for v in LAB["cby"].values())]], [0.33, 0.17, 0.33, 0.17])

H2("7.2 Who will collaborate next? (temporal link prediction)")
P("<b>Problem.</b> Given the co-authorship graph of a training window, rank all the pairs of "
  "researchers who have <i>never</i> written together by how likely they are to co-author a "
  "paper in the next window (Liben-Nowell and Kleinberg, 2007). <b>Protocol.</b> Core "
  "researchers have at least 2 papers in the training window and 1 in the label window; the "
  "logistic and boosting models are fit on split A and evaluated on split B; then features are "
  "computed from 2021-2025 only and scored against the papers actually published in 2026 "
  "(fetched afterwards, 2,161 works). Positives are rare (less than 1% of the pairs), so the "
  "main metric is the <b>average precision</b> (AP), compared with a random ranking.")
TBL([["Split", "Training years", "Label years", "Core researchers", "Candidate pairs",
      "New links", "Random AP"],
     ["A (fit)", "2014-2018", "2019-2021", LP["split_A"]["core_researchers"],
      LP["split_A"]["candidate_pairs"], LP["split_A"]["new_links"], LP["split_A"]["positive_rate"]],
     ["B (test)", "2018-2022", "2023-2025", LP["split_B"]["core_researchers"],
      LP["split_B"]["candidate_pairs"], LP["split_B"]["new_links"], LP["split_B"]["positive_rate"]],
     ["2026 hold-out", "2021-2025", "2026", PR["active_researchers"], PR["candidate_pairs"],
      PR["new_links_2026"], PR["positive_rate"]]], [0.16, 0.14, 0.13, 0.15, 0.15, 0.12, 0.15])
P("<b>Predictors.</b> Eight structural scores computed on the training graph: common neighbours, "
  "Jaccard, Adamic-Adar, resource allocation, preferential attachment, Katz (paths of length 2-4, "
  "beta = 0.05), inverse shortest path and a <b>time-decayed Adamic-Adar</b> proposed here, in "
  "which each shared co-author z contributes exp(-(T - last joint year)/2) for both links: a "
  "collaboration of last year counts more than one of five years ago. Semantic features: cosine "
  "similarity of the topics and fields of the two researchers, same institution. Activity: "
  "number of papers and recent papers. The learned models combine all of them.")
names_m = [("Preferential attachment", "pref_attach"), ("Common neighbours", "cn"),
           ("Adamic-Adar", "adamic_adar"), ("Katz", "katz"),
           ("Time-decayed Adamic-Adar (ours)", "aa_decay"),
           ("Gradient boosting (ours)", "gboost"), ("Logistic model (ours)", "logistic")]
rows = [["Method", "AUC 23-25", "AP 23-25 (lift)", "P@100", "AUC 2026", "AP 2026 (lift)", "P@100"]]
for lab_, k in names_m:
    r = RT["models"].get(k) or RT["heuristics"][k]
    q = PR.get(k)
    rows.append([lab_, r["auc"], f"{r['ap']} ({r['ap'] / RT['random']['ap']:.1f}x)", r["p_at_100"],
                 q["auc"] if q else "–", f"{q['ap']} ({q['ap'] / PR['random']['ap']:.1f}x)" if q else "–",
                 q["p_at_100"] if q else "–"])
rows.append(["Random ranking", 0.5, f"{RT['random']['ap']} (1x)", "–", 0.5,
             f"{PR['random']['ap']} (1x)", "–"])
TBL(rows, [0.27, 0.09, 0.17, 0.1, 0.09, 0.17, 0.11])
FIG("linkpred_lift.png", 0.9, "Figure 6 – Link prediction: average precision divided by the "
    "random baseline, on the 2023-2025 backtest and on the 2026 hold-out year.")
bs = RT["bootstrap"]
P(f"<b>Findings.</b> (1) The logistic model is the best method on both tests: in 2026 it is "
  f"{PR['logistic']['ap'] / PR['random']['ap']:.0f} times better than random, and "
  f"<b>{PR['hits_top']['10']} of its 10 top-ranked pairs really published together in 2026</b> "
  f"({PR['hits_top']['100']} of the top 100), whereas a random top-10 would contain "
  f"{10 * PR['random']['ap']:.2f} of them. (2) <b>Recency matters:</b> the time-decayed "
  f"Adamic-Adar beats the classic one on both tests; on 1,000 bootstrap resamples of the "
  f"backtest the AP gain is {bs['paired']['mean_diff']} (95% CI {bs['paired']['ci95'][0]} to "
  f"{bs['paired']['ci95'][1]}, negative in only {100 * bs['paired']['share_le_0']:.1f}% of the "
  f"resamples). (3) Gradient boosting has a high AUC but a low AP: with about a hundred positive "
  f"examples it overfits, and the simpler logistic model generalises better. (4) The ordering "
  f"of the methods is the same in the backtest and in 2026, so the conclusions are stable.")
abl = RT["ablation"]
TBL([["Features (gradient boosting)", "AUC", "AP"]] +
    [[k, v["auc"], v["ap"]] for k, v in abl.items()], [0.6, 0.2, 0.2])
P("<b>Ablation.</b> Adding the semantic features (topics, fields, institution) to the structure "
  f"raises the AUC from {abl['structure']['auc']} to {abl['structure+semantic']['auc']}: what "
  "people work on helps to predict whom they will work with, beyond who they already know.")
hits = PR.get("hits_examples", [])
TBL([["Rank in the 2026 forecast", "Pair that really co-authored in 2026"]] +
    [[h_["rank"], f"{esc(h_['a'])} – {esc(h_['b'])}"] for h_ in hits[:7]], [0.3, 0.7])
P("<b>Forecast.</b> The model trained on 2018-2025 ranks the pairs that have <i>never</i> "
  "co-authored in the whole 2014-2025 data. The most likely new collaborations of the four "
  "seed researchers are listed below (the score ranks the pairs; with balanced class weights it "
  "is not a calibrated probability).")
TBL([["#", "Seed researcher", "Predicted new collaborator"]] +
    [[i + 1, *(esc(x) for x in ((r["a_name"], r["b_name"]) if r["a_name"] in
      [LAB["authors"][s_] for s_ in LAB["seed"]] else (r["b_name"], r["a_name"])))]
     for i, r in enumerate(LP["forecast_seed"][:10])], [0.08, 0.42, 0.5])

H2("7.3 How many citations next year? (citation forecasting)")
P("Each (paper, year t) is a sample; the features use only the citation history up to t-1 "
  "(last 3 yearly counts, cumulative count, growth, age) and attributes known at publication "
  "(authors, references, field); the target is the number of citations received in year t. "
  "Models are fit on the target years 2016-2023, chosen on 2024, tested on 2025 and on the "
  "2026 hold-out (almost complete on 18/12/2026), each time refit on the past only. "
  "Baselines: last year's count, mean of the last two years, linear trend.")
T25, T26 = FC["test_2025"]["methods"], FC["holdout_2026"]["methods"]
lbl = {"last_year": "Last year (naive)", "mean_2y": "Mean of last 2 years", "trend": "Linear trend",
       "poisson_glm": "Poisson GLM", "gboost_poisson": "Gradient boosting (Poisson)"}
TBL([["Method", "MAE 2025", "Spearman 2025", "Total error 2025", "MAE 2026", "Spearman 2026",
      "Total error 2026"]] +
    [[lbl[k], T25[k]["mae"], T25[k]["spearman"], f"{T25[k]['total_error_pct']}%", T26[k]["mae"],
      T26[k]["spearman"], f"{T26[k]['total_error_pct']}%"] for k in lbl],
    [0.28, 0.1, 0.12, 0.12, 0.1, 0.12, 0.16])
P(f"<b>Findings.</b> There is no single winner, and the metric decides. On a single paper the naive "
  f"baseline has the lowest mean absolute error (citation counts are very skewed and most papers "
  f"repeat last year's count); the learned models rank papers much better (Spearman "
  f"{T25['gboost_poisson']['spearman']} vs {T25['last_year']['spearman']} in 2025) and the Poisson "
  f"GLM predicts <i>totals</i> without bias (error {T25['poisson_glm']['total_error_pct']}% in 2025 "
  f"vs {T25['last_year']['total_error_pct']}% for the naive baseline). The forecasts below are "
  f"portfolio totals, so the model was chosen on the validation year by the error on the total: "
  f"<b>{FC['chosen_on_validation']}</b>. The 80% interval of a portfolio comes from "
  f"{FC['portfolio_ratio_backtest']['n']} backtests (4 researchers x 5 years): actual/forecast "
  f"between {FC['portfolio_ratio_backtest']['p10']} and {FC['portfolio_ratio_backtest']['p90']} "
  f"(median {FC['portfolio_ratio_backtest']['median']}, so the model tends to overestimate "
  f"slightly). The 80% per-paper intervals of quantile boosting cover "
  f"{100 * FC['test_2025']['interval80_coverage']:.0f}% of the 2025 values.")
F27 = FC["seed_forecast_2027"]
TBL([["Researcher (collected papers)", "Observed 2026", "Forecast 2027", "80% interval"]] +
    [[f"{esc(k)} ({v['papers']})", v["observed_2026"], v["forecast_2027"],
      f"{v['interval80'][0]} – {v['interval80'][1]}"] for k, v in F27.items()],
    [0.4, 0.18, 0.18, 0.24])
FIG("citation_forecast.png", 0.9, "Figure 7 – Citations received per year by the collected papers "
    "of each seed researcher, and forecast for 2027.")

H2("7.4 A verifiable dataset (Merkle tree, RFC 6962)")
P("How can a reader be sure that the data analysed in this report is the data that was crawled? "
  "<font face='DVM'>provenance/merkle.py</font> builds a <b>Merkle tree</b> over every record of "
  "the crawl (one author, one paper, one citation link…), with the exact construction of RFC 6962 "
  "(Certificate Transparency): leaf = SHA-256(0x00 || record), node = SHA-256(0x01 || left || "
  "right). The <b>root</b> is a 64-character fingerprint of the whole dataset: changing one "
  "character of one record changes it. It is stored in <font face='DVM'>data/MANIFEST.json</font> "
  "and <b>in the database itself</b> (table DATASET_SNAPSHOTS, filled by build_sql.py), so the "
  "DBMS knows which exact crawl it holds.")
TBL([["Dataset", "Records", "Merkle root (SHA-256)"]] +
    [[k, v["records"], v["merkle_root"]] for k, v in MAN["datasets"].items()], [0.2, 0.1, 0.7])
recs_, leaves_, root_ = MK.tree(data)
mi = next(i for i, r_ in enumerate(recs_) if r_[0] == "works" and r_[1] == "W3083961251")
path_ = MK.proof(leaves_, mi)
P(f"An <b>inclusion proof</b> shows that one record belongs to the dataset with only "
  f"log2(n) hashes, without the other records. For the most cited paper "
  f"(W3083961251, leaf {mi} of {len(leaves_)}) the proof has {len(path_)} hashes and "
  f"verifies: {MK.verify_proof(leaves_[mi], mi, len(leaves_), path_, root_)}.")
CODE("""$ python provenance/merkle.py verify          # recompute the roots, compare with MANIFEST.json
dataset.json       OK       root 5ac5512ab6ffa834...
$ python provenance/merkle.py prove works W3083961251    # print and check an inclusion proof
SELECT merkle_root FROM DATASET_SNAPSHOTS;          -- the same root, inside Oracle""")

H2("7.5 A tool for any researcher in the world")
P("The whole method is packaged as a command that works for anyone indexed by OpenAlex. Before "
  "predicting, it <b>validates itself</b> on the network it has just crawled (train on old "
  "years, test on the last three) and prints its measured accuracy next to the predictions, so "
  "the user knows how much to trust them. Run on a completely different network, the one of "
  "Jure Leskovec (Stanford), with no change to the code:")
dv = DEMO["validation"]
CODE(f"""$ python lab/collab_forecast.py --names "Jure Leskovec" --max-authors 30
Self-validation: {dv['candidate_pairs']} candidate pairs, {dv['new_links']} real new collaborations
  AUC {dv['auc']}   average precision {dv['ap']} = {dv['lift_over_random']}x random
Most likely NEW collaborations: """ + ", ".join(p_["new_collaborator"] for p_ in DEMO["predictions"][:4]) + ", ...")
P("<b>Limitations.</b> The graph contains only the papers of the visited researchers (up to 50 "
  "each, the most cited ones), so links between two non-visited people can be missed and the "
  "citation sample over-represents successful papers; in the backtests the core researchers are "
  "required to publish in the label window (as in Liben-Nowell and Kleinberg), which the 2026 "
  "test does not require; the 2026 counts are nearly but not fully complete. The tests "
  "<font face='DVM'>tests/test_lab.py</font> check that no feature uses information posterior to "
  "its training window, by deleting that information and verifying that the features do not change.")


# ================================================================ 8 (v4) the world
WR = json.loads((ROOT / "world" / "results" / "world_results.json").read_text(encoding="utf-8"))
WD = json.loads((ROOT / "world" / "data" / "world.json").read_text(encoding="utf-8"))
WMETA = {c["iso2"]: c for c in json.loads((ROOT / "world" / "data" / "countries.json").read_text(encoding="utf-8"))}
WCACHE = len(json.loads((ROOT / "world" / "data" / "cache.json").read_text(encoding="utf-8")))
EXS = (ROOT / "webapp" / "data" / "examples.js").read_text(encoding="utf-8")
EX = json.loads(EXS[EXS.index("=") + 1:].strip().rstrip(";"))
sys.path.insert(0, str(ROOT / "tests"))
from sqlite_db import build_world_db, WORLD_TABLES  # noqa: E402
_wcon = build_world_db()
WCOUNT = {t: _wcon.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in WORLD_TABLES}
wn = lambda c: WMETA[c]["name"] if c in WMETA else c
WY = sorted(int(y) for y in WD["output"]); WL = str(WY[-1]); W0 = str(WY[0])
wsh = lambda c, y: WD["output"][y].get(c, 0) / WD["with_country"][y] * 100
EVW = WR["evaluation"]

H1("8. The world: an atlas of science (v4)")
P(f"Chapters 1-7 study four researchers. Chapter 8 applies the same pipeline (crawl, relational "
  f"model, SQL, network analysis, validated forecasting, web interface) to <b>the whole world</b>: "
  f"every country, every year from {W0} to {WL}, and the international co-authorship network "
  f"between them. In {WL} OpenAlex indexes {WD['with_country'][WL]:,} papers with at least one "
  f"identified country, against {WD['with_country'][W0]:,} in {W0}.")
FIG("world_map.png", 1.0, f"Figure 8 – Research output of every country in {WL} (lighter = more papers, "
    f"log scale) and the 30 largest international partnerships (pink: the largest, "
    f"{wn(WR['pairs_2025'][0][0])} – {wn(WR['pairs_2025'][0][1])}).")

H2("8.1 Counting the world without downloading it")
P("Downloading 8 million papers a year is impossible with a free API. The crawler "
  "<font face='DVM'>world/crawl_world.py</font> asks OpenAlex to <b>count on its own servers</b>: "
  "with <font face='DVM'>group_by=authorships.institutions.country_code</font>, one request "
  "returns the number of papers of every country for a filter. Three families of requests are "
  "enough: the output (and open-access output) of every country for each year; for each of the "
  f"{len(WR['egos'])} largest producers C and each year, the papers co-signed by C and every "
  "other country; and the papers of each country by field (26 fields) in 2015 and 2025. "
  f"In total <b>{WCACHE} requests</b>, cached so that the crawl can stop at the daily budget "
  "and resume.", ParagraphStyle("bl", parent=body, alignment=0))
sym = WR["symmetry"]
TBL([["Object", "Value"],
     ["Countries with output in " + WL, len([c for c, n in WD["output"][WL].items() if n])],
     ["Years of output", f"{W0}-{WL} ({len(WY)})"],
     ["Ego countries of the network (largest producers)", len(WR["egos"])],
     ["Country pairs x years of co-authorship", f"{len(WD['collab']) * len(WR['egos']) * (len(WR['egos']) - 1) // 2:,}"],
     ["Pairs counted from both sides that agree exactly", f"{sym['exact']:,} of {sym['pairs_checked']:,}"],
     ["OpenAlex requests", WCACHE]], [0.72, 0.28])
P("<b>A built-in consistency check.</b> The papers co-signed by Italy and Germany are counted "
  "twice: once among the partners of Italy, once among the partners of Germany. The two numbers "
  "come from different requests; if the method were wrong they would differ. All "
  f"{sym['pairs_checked']:,} pairs agree exactly, and every ego's count of papers with itself "
  "equals its total output (tests/test_world.py). The share of a country is computed on the papers "
  "with at least one known country; a paper with authors in two countries counts for both.")

H2("8.2 The world layer of the database")
P("Script <font face='DVM'>sql/05_world_schema.sql</font> adds six tables. COUNTRY_COLLAB is a "
  "<b>recursive N:M relationship</b> of COUNTRIES with itself, stored once per pair: the CHECK "
  "iso_a &lt; iso_b forbids storing a pair twice or a country with itself; the view V_COLLAB_BOTH "
  "gives both directions. Other constraints: open access never above the total, latitude and "
  "longitude in range, papers with a known country never above all papers, foreign keys to the "
  "countries, fields and years. <font face='DVM'>world/build_world_sql.py</font> generates "
  "<font face='DVM'>sql/06_world_data.sql</font>.")
TBL([["Table", "Rows", "Content"],
     ["COUNTRIES", WCOUNT["COUNTRIES"], "ISO code, name, region, sub-region, centroid, major producer flag"],
     ["WORLD_OUTPUT", WCOUNT["WORLD_OUTPUT"], "all papers and papers with a known country, per year"],
     ["COUNTRY_OUTPUT", f"{WCOUNT['COUNTRY_OUTPUT']:,}", "papers and open-access papers of a country in a year"],
     ["COUNTRY_COLLAB", f"{WCOUNT['COUNTRY_COLLAB']:,}", "papers co-signed by two major countries in a year"],
     ["RESEARCH_FIELDS", WCOUNT["RESEARCH_FIELDS"], "the 26 fields of the OpenAlex taxonomy"],
     ["COUNTRY_FIELD_OUTPUT", f"{WCOUNT['COUNTRY_FIELD_OUTPUT']:,}", "papers of a country in a field, 2015 and 2025"]],
    [0.27, 0.11, 0.62])

H2("8.3 Queries on the world (sql/07_world_queries.sql)")
WQ = {"Q30": "The 10 largest producers of 2025 and their share of world output (RANK)",
      "Q31": "The shift: ranks in 2000 and 2025 (self-join on the year)",
      "Q32": "The first year China published more than the United States",
      "Q33": "Italy: change on the previous year (LAG) and 3-year moving average (window frame)",
      "Q34": "Top 3 partners of five countries on five continents (ROW_NUMBER on a view)",
      "Q35": "Strongest ties relative to size: Salton's cosine",
      "Q36": "Fastest-growing partnerships 2014-2025 (compound annual growth, POWER)",
      "Q37": "Open access by region, with the total (GROUP BY + UNION ALL)",
      "Q38": "Specialisation: revealed comparative advantage by field (nested windows)",
      "Q39": "Recursive WITH + CYCLE: strong-tie hops from Italy",
      "Q40": "Relational division: countries that co-published with every major country",
      "Q41": "The gravity law in SQL: CORR of log flows and log masses"}
for q, d in WQ.items():
    render_query(q, d)

H2("8.4 Findings")
cn, us = "CN", "US"
P(f"<b>The centre of gravity has moved.</b> China signed {wsh(cn, W0):.0f}% of the world's papers "
  f"in {W0} and {wsh(cn, WL):.0f}% in {WL}; the United States went from {wsh(us, W0):.0f}% to "
  f"{wsh(us, WL):.0f}%. China overtook the United States in {res['Q32']['rows'][0][0]} (Q32). "
  f"Indonesia, India and Brazil are now among the six largest producers, and the countries that "
  f"climbed most since 2000 are in Central Asia, the Middle East and South Asia (Q31). Some sudden "
  f"steps in the series (China 2009-2015, the United States 2022-2023) most likely come from "
  f"changes in how OpenAlex links papers to institutions, a limit of the source.")
FIG("world_share.png", 0.95, "Figure 9 – Share of the world's papers with at least one author in "
    "the country, six largest producers of 2025.")
P(f"<b>Size explains most partnerships, but not all.</b> The log of joint papers correlates "
  f"{res['Q41']['rows'][0][1]} with the log of the product of the two outputs over "
  f"{res['Q41']['rows'][0][0]} pairs (Q41): a gravity law. Relative to size (Salton's cosine, Q35) "
  f"the closest ties are regional or historical (Egypt-Saudi Arabia, China-Hong Kong, "
  f"Switzerland-Germany, Belgium-Netherlands). The fastest-growing large partnerships since 2014 "
  f"involve China, India and Saudi Arabia (Q36). From Italy, every major country connected by "
  f"strong ties (10,000+ joint papers) is at most {max(r[0] for r in res['Q39']['rows'])} hops away (Q39).")

H2("8.5 Forecasting every partnership to 2027 (gravity model)")
P("<b>Model.</b> In economics the gravity model predicts the trade between two countries from "
  "their size and their past ties. Here it predicts joint papers two years ahead: a Poisson GLM "
  "of the future count on the log of the past counts (t, t-1, t-3), the log output of both "
  "countries, their recent growth, the growth of the pair and a same-region flag; all features "
  "use only years up to t. It is fit on target years 2018 to (test year - 2) and tested <b>out of "
  "time</b> on 2024 and 2025, on every pair with at least 20 joint papers, against three rules: "
  "no change, linear trend, compound growth. 2026 is not used: it is still being indexed. The "
  "80% interval of a forecast comes from the distribution of the backtest errors.")
LBLW = {"gravity_poisson": "Gravity model (Poisson GLM)", "last_value": "No change",
        "linear_trend": "Linear trend", "compound_growth": "Compound growth (3 years)"}
TBL([["Method", "Error 2024", "Error 2025", "Total 2024", "Total 2025", "Growth ranking 2025"]] +
    [[LBLW[k], f"{EVW['2024']['methods'][k]['wape']}%", f"{EVW['2025']['methods'][k]['wape']}%",
      f"{EVW['2024']['methods'][k]['total_error_pct']:+}%", f"{EVW['2025']['methods'][k]['total_error_pct']:+}%",
      EVW['2025']['methods'][k]['spearman_growth'] if k != 'last_value' else '–'] for k in LBLW],
    [0.31, 0.12, 0.12, 0.13, 0.13, 0.19])
P(f"Error: weighted absolute percentage error over {EVW['2025']['pairs']:,} pairs. Total: error "
  f"on the sum of all pairs. Growth ranking: Spearman correlation between predicted and real "
  f"growth of each pair. <b>Result.</b> In 2025 the gravity model is the most accurate "
  f"({EVW['2025']['methods']['gravity_poisson']['wape']}% against "
  f"{EVW['2025']['methods']['linear_trend']['wape']}% for the best rule) and the only method that "
  f"ranks the pairs by growth better than chance ({EVW['2025']['methods']['gravity_poisson']['spearman_growth']}); "
  f"in 2024 it ties the linear trend ({EVW['2024']['methods']['gravity_poisson']['wape']}% against "
  f"{EVW['2024']['methods']['linear_trend']['wape']}%). The rule \"no change\" underestimates the "
  f"total by about 12%: international collaboration keeps growing.")
CF = EVW["coef"]
P("The largest coefficients are the recent level of the pair (" + str(CF["log n(t)"]) + "), its "
  "level three years earlier (" + str(CF["log n(t-3)"]) + "), the growth of the pair (" +
  str(CF["pair growth (3y)"]) + ") and of the first country (" + str(CF["growth i (3y)"]) + "): "
  "partnerships have momentum, and growing countries pull their partners.")
FIG("world_forecast.png", 0.95, "Figure 10 – Fastest-growing large partnerships (3,000+ joint papers "
    "in 2025): papers in 2025 and forecast for 2027 with 80% interval.")
TOPF = WR["forecast_2027"][:8]
TBL([["Largest partnerships", "2025", "Forecast 2027", "80% interval"]] +
    [[f"{wn(r['a'])} – {wn(r['b'])}", f"{r['n_2025']:,}", f"{r['f_2027']:,.0f}",
      f"{r['lo']:,.0f} – {r['hi']:,.0f}"] for r in TOPF], [0.44, 0.16, 0.18, 0.22])

H2("8.6 Atlas of world science: a web app for anyone")
P("<font face='DVM'>webapp/</font> turns the chapter into an interactive atlas (Figure 8 is its "
  "first screen): a world map (click a country for its output, growth, open-access share, main "
  "partners and specialisation), the shift of world output, the largest partnerships and the "
  "brokers of the network, the forecast with its out-of-time test, and a <b>search box for any "
  "researcher in the world</b>. For a researcher, <font face='DVM'>webapp/engine.js</font> reads "
  "their papers and those of their 25 closest co-authors from OpenAlex, <b>tests itself</b> (it "
  "predicts the last four years from the years before and measures the average precision against "
  "a random ranking), then lists the most likely new collaborators with the co-authors through "
  "whom they are connected. The engine is the method of Chapter 7 (time-decayed Adamic-Adar) "
  "rewritten in JavaScript; it runs in the browser and in Node, has its own unit tests, and the "
  "examples shipped with the app are computed by the same file.")
exrows = []
for v in EX.values():
    t = v["test"]
    lift = f"{t['apDecay'] / t['random']:.1f}x" if t.get("apDecay") and t["random"] else "–"
    exrows.append([esc(v["seed"]["name"]), t["candidates"], t["newLinks"], lift,
                   esc(v["predictions"][0]["name"]) if v["predictions"] else "–"])
TBL([["Researcher", "Candidates", "New co-authors 2022-25", "Self-test (AP vs random)", "Top prediction"]] + exrows,
    [0.22, 0.13, 0.2, 0.2, 0.25])
P("The self-test is honest about its uncertainty: for one person there are only a handful of new "
  "co-authors to predict, so the measured gain varies a lot (from no gain to 25 times random), and "
  "when there is nothing to test the app says so instead of showing a score. Hosted as a page "
  "whose security policy blocks outside requests, the app shows these examples; opened from the "
  "project folder, it searches anyone live.")
P("<b>Limitations.</b> OpenAlex assigns countries through institutions, so papers without an "
  "affiliation are not counted and coverage varies by country; only pairs involving the 40 "
  "largest producers are in the network (the database keeps the pairs among them); shares double "
  "count co-signed papers by design; the forecast assumes that the next two years resemble the "
  "past ones.")

H1("9. Testing")
P("The project has an automated <b>pytest</b> suite of 68 tests "
  "(<font face='DVM'>python -m pytest tests</font>), all passing. No Oracle server is needed: "
  "<font face='DVM'>tests/sqlite_db.py</font> loads the real scripts into an in-memory SQLite "
  "database, translating the Oracle dialect on the fly (types, TO_DATE, triggers, FETCH FIRST, "
  "CYCLE) and rewriting the Oracle-only operators PIVOT and ROLLUP in standard SQL; the PL/SQL "
  "function and procedure are emulated in Python with the same algorithm.")
B(["<b>tests/test_crawler.py</b> (5 tests) – crawler with simulated OpenAlex answers (no "
   "network): homonym resolution, cursor pagination, the per-author limit, the format of the "
   "extracted records and the enrichment pass (batched request, only internal links kept).",
   "<b>tests/test_database.py</b> (24 tests) – the generated script is up to date with the dataset; "
   "row counts; 8 violations of CHECK, FK and trigger rules are rejected; ON DELETE CASCADE / SET "
   "NULL; the citation-log trigger; all 29 queries run; and <i>cross-checks</i> between queries "
   "(SQL h-index = PL/SQL h-index = Python h-index, PIVOT = GROUP BY, ROLLUP grand total = sum of "
   "details, running totals are cumulative, the division result really covers every year, the "
   "recursive closure of Q21 equals a Python graph traversal).",
   "<b>tests/test_lab.py</b> (20 tests, v3) – Merkle roots, tamper detection, inclusion proofs on "
   "every record and on every tree shape, the root stored in the database, heuristics on a toy "
   "graph, and the <b>anti-leakage</b> tests of link prediction and forecasting.",
   "<b>tests/test_world.py</b> (19 tests, v4) – both sides of every partnership agree; no country "
   "above the world; the world tables and 6 constraint violations; the 12 world queries run and "
   "are cross-checked against Python (shares, the China-US crossover, the recursive hops against a "
   "breadth-first search, the relational division, CORR against NumPy); anti-leakage of the gravity "
   "features; the web-app data; the JavaScript engine (Node).",
   "<b>tests/test_sqlite.py</b> – runs every query and saves the results in "
   "tests/query_results.json, used for Section 5.",
   "The dataset saved in the workspace was verified against the data returned by the API with a "
   "SHA-1 checksum."])

# ---------------------------------------------------------------- 7
H1("10. Conclusions and limitations")
P("The project implements the full path from raw web data to a constrained relational database "
  "that can answer non-trivial questions on research activity. The separation between crawler, "
  "intermediate JSON and SQL generation makes every step reproducible and replaceable.")
B(["The crawl is limited to 25 publications per seed (2019-2025, articles and book chapters) and "
   "to the first 12 authors of each paper, to keep the database small enough for Live SQL.",
   "Name disambiguation relies on OpenAlex (e.g. 'Giancarlo Sperlí' is stored with the accent used "
   "by the source); homonyms are resolved by choosing the most productive profile.",
   "Only citations between stored papers are kept (20 links): references to papers outside the "
   "database would violate referential integrity. A larger crawl (--depth 1) would make the citation "
   "graph denser.",
   "Implemented in v4: the world layer and the Atlas web app. Next steps: an OpenAlex API key "
   "to extend the network beyond the 40 largest producers and to read every paper of a researcher, "
   "calibrated probabilities, and a yearly re-run that scores the 2027 forecasts.",
   "Implemented in v3: link prediction and citation forecasting validated out of time, a "
   "verifiable dataset and a reusable tool. Next steps: calibrated probabilities, a larger "
   "crawl with an OpenAlex API key (cursor paging), and a live web version of the tool.",
   "Implemented in v2: the citation links (ring relationship CITES), the yearly citations, "
   "the network analysis and the dashboard. Further extensions: periodic re-crawls feeding "
   "CITATION_LOG, and topic trends over time."])
H2("Appendix – project structure")
CODE("""project/
├── crawler/crawler.py        web crawler (OpenAlex REST API, BFS, pagination)
├── crawler/build_sql.py      dataset.json -> sql/02_data.sql
├── data/dataset.json         crawled + enriched data (18/12/2026)
├── sql/00_drop.sql  01_schema.sql  02_data.sql  03_queries.sql  04_advanced_queries.sql
├── analytics/analyze.py      network analysis + figures (NetworkX, matplotlib)
├── dashboard/index.html      interactive dashboard (data.js generated)
├── tests/sqlite_db.py  test_crawler.py  test_database.py  test_lab.py  test_sqlite.py
├── lab/                      v3: lab dataset, link prediction, forecasting, collab_forecast.py
├── provenance/merkle.py      v3: Merkle tree (RFC 6962), MANIFEST, inclusion proofs
├── world/                    v4: world crawler, gravity model, figures, SQL generator
├── sql/05_world_schema.sql  06_world_data.sql  07_world_queries.sql   v4: world layer
├── webapp/                   v4: Atlas of world science (index.html, app.js, engine.js)
├── run_all.py                rebuilds everything (SQL, tests, figures, report)
├── report/build_report.py    generates this report
└── README.md""")


def cover(c, doc):
    c.saveState()
    c.setFillColor(NAVY); c.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
    img = FIGS / "cover_map.png"
    if img.exists():
        w = A4[0]; h = w * 4.6 / 8.27
        c.drawImage(str(img), 0, 9.6 * cm, width=w, height=h)
    c.setFillColor(ORANGE); c.rect(2 * cm, 9.15 * cm, 1.6 * cm, 0.08 * cm, stroke=0, fill=1)
    c.restoreState()


def footer(c, doc):
    c.saveState()
    c.setStrokeColor(RULE); c.setLineWidth(0.5); c.line(2 * cm, 1.45 * cm, A4[0] - 2 * cm, 1.45 * cm)
    c.setFont("DV", 7.5); c.setFillColor(DGREY)
    c.drawString(2 * cm, 1.0 * cm, "ScholarScope · From four researchers to the whole world · Lokmane Amari")
    c.setFont("DVB", 8); c.setFillColor(NAVY)
    c.drawRightString(A4[0] - 2 * cm, 1.0 * cm, str(doc.page))
    c.restoreState()


out = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "report" / "Project_Report.pdf")
SimpleDocTemplate(out, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                  bottomMargin=1.8 * cm, title="ScholarScope – From four researchers to the whole world", author="Lokmane AMARI"
                  ).build(S, onFirstPage=cover, onLaterPages=footer)
print("report written to", out)
