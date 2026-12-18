-- Author: Lokmane AMARI
-- =====================================================================
-- 04_advanced_queries.sql  -  Advanced analytics (Oracle Live SQL) - v2
-- Run after 01_schema.sql and 02_data.sql (on a fresh load, before the
-- UPDATE of Q13). Uses the v2 tables CITES and CITATIONS_BY_YEAR, the view
-- V_COAUTHOR_EDGES and the PL/SQL objects FN_H_INDEX / SP_RESEARCHER_PROFILE.
-- Constructs: window functions, recursive WITH, PIVOT, ROLLUP, relational
-- division, CASE + EXISTS, PL/SQL called from SQL.
-- =====================================================================

-- Q16. Window function RANK() OVER (PARTITION BY ...)
--      The 3 most cited papers of each seed researcher.
SELECT full_name, rnk, title, cited_by_count
FROM   (SELECT r.full_name, p.title, p.cited_by_count,
               RANK() OVER (PARTITION BY r.researcher_id
                            ORDER BY p.cited_by_count DESC) AS rnk
        FROM   RESEARCHERS r
               JOIN AUTHORSHIPS  a ON a.researcher_id  = r.researcher_id
               JOIN PUBLICATIONS p ON p.publication_id = a.publication_id
        WHERE  r.is_seed = 'Y') t
WHERE  rnk <= 3
ORDER  BY full_name, rnk;

-- Q17. Window function ROW_NUMBER(): h-index computed in pure SQL
--      h = largest rank n such that the n-th most cited paper has >= n citations.
--      Compared with the global h-index given by OpenAlex.
SELECT full_name, h_index_openalex,
       MAX(CASE WHEN cited_by_count >= rn THEN rn ELSE 0 END) AS h_index_db,
       COUNT(*) AS papers_in_db
FROM   (SELECT r.full_name, r.h_index AS h_index_openalex, p.cited_by_count,
               ROW_NUMBER() OVER (PARTITION BY r.researcher_id
                                  ORDER BY p.cited_by_count DESC) AS rn
        FROM   RESEARCHERS r
               JOIN AUTHORSHIPS  a ON a.researcher_id  = r.researcher_id
               JOIN PUBLICATIONS p ON p.publication_id = a.publication_id
        WHERE  r.is_seed = 'Y') t
GROUP  BY full_name, h_index_openalex
ORDER  BY h_index_db DESC, full_name;

-- Q18. Window function with frame: running total (SUM ... OVER ORDER BY)
--      Citations received each year by the papers of each seed, and cumulative total.
SELECT r.full_name, c.cit_year,
       SUM(c.n_citations) AS citations_in_year,
       SUM(SUM(c.n_citations)) OVER (PARTITION BY r.full_name
                                     ORDER BY c.cit_year) AS cumulative
FROM   RESEARCHERS r
       JOIN AUTHORSHIPS       a ON a.researcher_id  = r.researcher_id
       JOIN CITATIONS_BY_YEAR c ON c.publication_id = a.publication_id
WHERE  r.is_seed = 'Y' AND c.cit_year BETWEEN 2019 AND 2025
GROUP  BY r.full_name, c.cit_year
ORDER  BY r.full_name, c.cit_year;

-- Q19. Window function LAG(): year-over-year growth of the citations
--      received by the whole collection (complete years only).
SELECT cit_year, n_citations,
       LAG(n_citations) OVER (ORDER BY cit_year) AS previous_year,
       ROUND(100.0 * (n_citations - LAG(n_citations) OVER (ORDER BY cit_year))
             / LAG(n_citations) OVER (ORDER BY cit_year), 1) AS growth_pct
FROM   (SELECT cit_year, SUM(n_citations) AS n_citations
        FROM   CITATIONS_BY_YEAR
        WHERE  cit_year BETWEEN 2019 AND 2025
        GROUP  BY cit_year) y
ORDER  BY cit_year;

-- Q20. Recursive WITH (graph traversal) with CYCLE clause
--      "Degrees of separation": co-authorship distance of every researcher
--      from Vincenzo Moscato (BFS on V_COAUTHOR_EDGES, at most 3 hops).
WITH dist (researcher_id, hops) AS (
    SELECT researcher_id, 0
    FROM   RESEARCHERS
    WHERE  full_name = 'Vincenzo Moscato'
    UNION ALL
    SELECT e.dst, d.hops + 1
    FROM   dist d JOIN V_COAUTHOR_EDGES e ON e.src = d.researcher_id
    WHERE  d.hops < 3
) CYCLE researcher_id SET is_cycle TO 'Y' DEFAULT 'N'
SELECT hops AS distance, COUNT(*) AS n_researchers
FROM   (SELECT researcher_id, MIN(hops) AS hops FROM dist GROUP BY researcher_id) m
GROUP  BY hops
ORDER  BY hops;

-- Q21. Recursive WITH on the ring relationship CITES
--      Influence of a paper inside the collection: how many papers cite it
--      directly OR indirectly (transitive closure), and the longest chain.
WITH reach (root_id, citing_id, lvl) AS (
    SELECT cited_id, citing_id, 1 FROM CITES
    UNION ALL
    SELECT r.root_id, c.citing_id, r.lvl + 1
    FROM   reach r JOIN CITES c ON c.cited_id = r.citing_id
    WHERE  r.lvl < 10
) CYCLE citing_id SET is_cycle TO 'Y' DEFAULT 'N'
SELECT p.title, COUNT(DISTINCT r.citing_id) AS influenced_papers,
       MAX(r.lvl) AS longest_chain
FROM   reach r JOIN PUBLICATIONS p ON p.publication_id = r.root_id
GROUP  BY p.publication_id, p.title
ORDER  BY influenced_papers DESC, longest_chain DESC, p.title
FETCH  FIRST 8 ROWS ONLY;

-- Q22. GROUP BY ROLLUP + GROUPING(): sub-totals per field and grand total
SELECT CASE WHEN GROUPING(t.field_name) = 1 THEN '== ALL FIELDS =='
            ELSE t.field_name END AS field_name,
       CASE WHEN GROUPING(p.pub_type) = 1 THEN '(subtotal)'
            ELSE p.pub_type END AS pub_type,
       COUNT(*) AS n_papers, SUM(p.cited_by_count) AS citations
FROM   PUBLICATIONS p JOIN TOPICS t ON t.topic_name = p.topic_name
GROUP  BY ROLLUP (t.field_name, p.pub_type)
ORDER  BY GROUPING(t.field_name), t.field_name, GROUPING(p.pub_type), p.pub_type;

-- Q23. PIVOT: publications of each seed researcher per year (one column per year)
SELECT *
FROM   (SELECT r.full_name, p.pub_year
        FROM   RESEARCHERS r
               JOIN AUTHORSHIPS  a ON a.researcher_id  = r.researcher_id
               JOIN PUBLICATIONS p ON p.publication_id = a.publication_id
        WHERE  r.is_seed = 'Y')
PIVOT  (COUNT(*) FOR pub_year IN (2019 AS y2019, 2020 AS y2020, 2021 AS y2021,
                                  2022 AS y2022, 2023 AS y2023, 2024 AS y2024,
                                  2025 AS y2025))
ORDER  BY full_name;

-- Q24. Relational DIVISION (double NOT EXISTS)
--      Researchers who published at least one collected paper in EVERY year 2020-2024.
SELECT r.full_name
FROM   RESEARCHERS r
WHERE  NOT EXISTS (
         SELECT *
         FROM   (SELECT DISTINCT pub_year FROM PUBLICATIONS
                 WHERE  pub_year BETWEEN 2020 AND 2024) y
         WHERE  NOT EXISTS (
                  SELECT *
                  FROM   AUTHORSHIPS a JOIN PUBLICATIONS p ON p.publication_id = a.publication_id
                  WHERE  a.researcher_id = r.researcher_id
                    AND  p.pub_year = y.pub_year))
ORDER  BY r.full_name;

-- Q25. CASE + EXISTS: how many internal citations are "self-citations"
--      (the citing and the cited paper share at least one author)?
SELECT COUNT(*) AS internal_citations,
       SUM(CASE WHEN EXISTS (SELECT *
                             FROM   AUTHORSHIPS a1
                                    JOIN AUTHORSHIPS a2 ON a2.researcher_id = a1.researcher_id
                             WHERE  a1.publication_id = c.citing_id
                               AND  a2.publication_id = c.cited_id)
                THEN 1 ELSE 0 END) AS shared_author_citations
FROM   CITES c;

-- Q26. Data-quality check: citations that go "back in time"
--      (the citing paper has an earlier official date than the cited one;
--      typical of preprints and online-first articles).
SELECT pc.title AS citing_paper, pc.pub_date AS citing_date,
       pd.title AS cited_paper,  pd.pub_date AS cited_date
FROM   CITES c
       JOIN PUBLICATIONS pc ON pc.publication_id = c.citing_id
       JOIN PUBLICATIONS pd ON pd.publication_id = c.cited_id
WHERE  pc.pub_date < pd.pub_date
ORDER  BY pc.pub_date;

-- Q27. Network centrality with DENSE_RANK(): the best-connected co-authors
--      (non-seed researchers ranked by number of distinct co-authors).
SELECT full_name, n_coauthors, joint_authorships,
       DENSE_RANK() OVER (ORDER BY n_coauthors DESC) AS rnk
FROM   (SELECT r.researcher_id, r.full_name, COUNT(*) AS n_coauthors,
               SUM(e.weight) AS joint_authorships
        FROM   V_COAUTHOR_EDGES e JOIN RESEARCHERS r ON r.researcher_id = e.src
        WHERE  r.is_seed = 'N'
        GROUP  BY r.researcher_id, r.full_name) t
ORDER  BY rnk, joint_authorships DESC, full_name
FETCH  FIRST 10 ROWS ONLY;

-- Q28. PL/SQL stored function called from SQL: FN_H_INDEX
--      (must give the same result as the pure-SQL version of Q17).
SELECT full_name, h_index AS h_index_openalex, FN_H_INDEX(researcher_id) AS h_index_db
FROM   RESEARCHERS
WHERE  is_seed = 'Y'
ORDER  BY h_index_db DESC, full_name;

-- Q29. PL/SQL stored procedure with cursor and exception handling
--      (second call shows the NO_DATA_FOUND handler).  @oracle-only
SET SERVEROUTPUT ON
BEGIN
    SP_RESEARCHER_PROFILE('Vincenzo Moscato');
    SP_RESEARCHER_PROFILE('Nobody Known');
END;
/
