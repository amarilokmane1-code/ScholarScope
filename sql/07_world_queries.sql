-- Author: Lokmane AMARI
-- =====================================================================
-- 07_world_queries.sql  -  The geography of science (Oracle Live SQL) - v4
-- Run after 05_world_schema.sql and 06_world_data.sql.
-- Constructs: RANK / ROW_NUMBER / LAG / moving windows, self-joins on
-- years, recursive WITH + CYCLE on the country network, relational
-- division, Salton's cosine, CAGR with POWER, CORR aggregate.
-- Share = papers of the country / papers with at least one known country.
-- =====================================================================

-- Q30. The 10 largest producers of 2025 and their share of world output.
SELECT RANK() OVER (ORDER BY o.n_works DESC) AS rnk, c.name, o.n_works,
       ROUND(100.0 * o.n_works / w.n_with_country, 2) AS pct_world
FROM   COUNTRY_OUTPUT o
       JOIN COUNTRIES    c ON c.iso2 = o.iso2
       JOIN WORLD_OUTPUT w ON w.pub_year = o.pub_year
WHERE  o.pub_year = 2025
ORDER  BY o.n_works DESC
FETCH FIRST 10 ROWS ONLY;

-- Q31. The shift: rank of the major countries in 2000 and in 2025 (self-join on the year).
SELECT c.name, r00.rnk AS rank_2000, r25.rnk AS rank_2025, r00.rnk - r25.rnk AS places_gained
FROM   (SELECT iso2, RANK() OVER (ORDER BY n_works DESC) AS rnk
        FROM COUNTRY_OUTPUT WHERE pub_year = 2000) r00
       JOIN (SELECT iso2, RANK() OVER (ORDER BY n_works DESC) AS rnk
             FROM COUNTRY_OUTPUT WHERE pub_year = 2025) r25 ON r25.iso2 = r00.iso2
       JOIN COUNTRIES c ON c.iso2 = r00.iso2
WHERE  c.is_major = 1
ORDER  BY places_gained DESC, rank_2025
FETCH FIRST 12 ROWS ONLY;

-- Q32. The first year in which China published more than the United States.
SELECT MIN(cn.pub_year) AS first_year_china_ahead,
       MAX(CASE WHEN cn.pub_year = 2025 THEN cn.n_works - us.n_works END) AS lead_in_2025
FROM   COUNTRY_OUTPUT cn
       JOIN COUNTRY_OUTPUT us ON us.pub_year = cn.pub_year AND us.iso2 = 'US'
WHERE  cn.iso2 = 'CN' AND cn.n_works > us.n_works;

-- Q33. Italy: growth on the previous year (LAG) and 3-year moving average (window frame).
SELECT pub_year, n_works,
       n_works - LAG(n_works) OVER (ORDER BY pub_year) AS change_on_prev_year,
       ROUND(AVG(n_works) OVER (ORDER BY pub_year ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)) AS moving_avg_3y,
       ROUND(100.0 * n_open_access / n_works, 1) AS pct_open_access
FROM   COUNTRY_OUTPUT
WHERE  iso2 = 'IT' AND pub_year >= 2014
ORDER  BY pub_year;

-- Q34. Top 3 partners of five countries on five continents in 2025 (ROW_NUMBER on a view).
SELECT c.name AS country, rn, p.name AS partner, n_works
FROM   (SELECT iso, partner, n_works,
               ROW_NUMBER() OVER (PARTITION BY iso ORDER BY n_works DESC) AS rn
        FROM   V_COLLAB_BOTH
        WHERE  pub_year = 2025 AND iso IN ('IT', 'US', 'CN', 'BR', 'NG')) t
       JOIN COUNTRIES c ON c.iso2 = t.iso
       JOIN COUNTRIES p ON p.iso2 = t.partner
WHERE  rn <= 3
ORDER  BY country, rn;

-- Q35. Strongest ties relative to size (Salton's cosine: n_ab / sqrt(n_a * n_b)), 2025.
--      Raw counts favour big countries; the cosine reveals close partners of any size.
SELECT a.name AS country_a, b.name AS country_b, k.n_works,
       ROUND(1.0 * k.n_works / SQRT(oa.n_works * ob.n_works), 4) AS salton
FROM   COUNTRY_COLLAB k
       JOIN COUNTRY_OUTPUT oa ON oa.iso2 = k.iso_a AND oa.pub_year = k.pub_year
       JOIN COUNTRY_OUTPUT ob ON ob.iso2 = k.iso_b AND ob.pub_year = k.pub_year
       JOIN COUNTRIES a ON a.iso2 = k.iso_a
       JOIN COUNTRIES b ON b.iso2 = k.iso_b
WHERE  k.pub_year = 2025
ORDER  BY salton DESC
FETCH FIRST 10 ROWS ONLY;

-- Q36. Fastest-growing partnerships 2014-2025 (compound annual growth rate, POWER),
--      among pairs with at least 1,000 joint papers in 2014.
SELECT a.name AS country_a, b.name AS country_b, k14.n_works AS n_2014, k25.n_works AS n_2025,
       ROUND(100 * (POWER(1.0 * k25.n_works / k14.n_works, 1.0 / 11) - 1), 1) AS cagr_pct
FROM   COUNTRY_COLLAB k14
       JOIN COUNTRY_COLLAB k25 ON k25.iso_a = k14.iso_a AND k25.iso_b = k14.iso_b
                              AND k25.pub_year = 2025
       JOIN COUNTRIES a ON a.iso2 = k14.iso_a
       JOIN COUNTRIES b ON b.iso2 = k14.iso_b
WHERE  k14.pub_year = 2014 AND k14.n_works >= 1000
ORDER  BY cagr_pct DESC
FETCH FIRST 10 ROWS ONLY;

-- Q37. Open access by region in 2025, with the world total (GROUP BY + UNION ALL).
SELECT region, SUM(n_works) AS n_works, ROUND(100.0 * SUM(n_open_access) / SUM(n_works), 1) AS pct_oa
FROM   COUNTRY_OUTPUT o JOIN COUNTRIES c ON c.iso2 = o.iso2
WHERE  pub_year = 2025
GROUP  BY region
UNION ALL
SELECT 'Sum over countries', SUM(n_works), ROUND(100.0 * SUM(n_open_access) / SUM(n_works), 1)
FROM   COUNTRY_OUTPUT WHERE pub_year = 2025
ORDER  BY 3 DESC;

-- Q38. Specialisation: revealed comparative advantage (RCA) of each country in each field,
--      2025, relative to the 40 major countries; the top field of eight countries.
--      RCA = (share of the field in the country) / (share of the field in all of them).
SELECT name, field, ROUND(rca, 2) AS rca
FROM   (SELECT name, field, rca,
               ROW_NUMBER() OVER (PARTITION BY name ORDER BY rca DESC) AS rn
        FROM   (SELECT c.name, f.name AS field,
                       (1.0 * x.n_works / SUM(x.n_works) OVER (PARTITION BY x.iso2)) /
                       (1.0 * SUM(x.n_works) OVER (PARTITION BY x.field_id) / SUM(x.n_works) OVER ()) AS rca
                FROM   COUNTRY_FIELD_OUTPUT x
                       JOIN COUNTRIES       c ON c.iso2 = x.iso2
                       JOIN RESEARCH_FIELDS f ON f.field_id = x.field_id
                WHERE  x.pub_year = 2025) r) t
WHERE  rn = 1 AND name IN ('Italy', 'United States', 'China', 'India', 'Germany', 'Brazil', 'Nigeria', 'Japan')
ORDER  BY rca DESC;

-- Q39. Recursive WITH + CYCLE: how many "strong ties" (>= 10,000 joint papers in 2025)
--      separate Italy from every major country?
WITH hops (iso, dist) AS (
    SELECT 'IT', 0 FROM DUAL
    UNION ALL
    SELECT b.partner, h.dist + 1
    FROM   hops h JOIN V_COLLAB_BOTH b ON b.iso = h.iso
    WHERE  b.pub_year = 2025 AND b.n_works >= 10000 AND h.dist < 4
) CYCLE iso SET is_cycle TO 'Y' DEFAULT 'N'
SELECT dist, COUNT(*) AS countries
FROM   (SELECT iso, MIN(dist) AS dist FROM hops GROUP BY iso)
GROUP  BY dist
ORDER  BY dist;

-- Q40. Relational division: major countries that co-published with EVERY other major
--      country in 2025 (no major country without a joint paper).
SELECT c.name
FROM   COUNTRIES c
WHERE  c.is_major = 1
AND    NOT EXISTS (SELECT 1 FROM COUNTRIES d
                   WHERE  d.is_major = 1 AND d.iso2 <> c.iso2
                   AND    NOT EXISTS (SELECT 1 FROM V_COLLAB_BOTH b
                                      WHERE b.iso = c.iso2 AND b.partner = d.iso2
                                      AND   b.pub_year = 2025))
ORDER  BY c.name;

-- Q41. The gravity law in SQL: correlation between log(joint papers) and
--      log(output_a x output_b) over all pairs of 2025 (CORR aggregate).
SELECT COUNT(*) AS pairs,
       ROUND(CORR(LN(k.n_works), LN(oa.n_works) + LN(ob.n_works)), 3) AS corr_log_gravity
FROM   COUNTRY_COLLAB k
       JOIN COUNTRY_OUTPUT oa ON oa.iso2 = k.iso_a AND oa.pub_year = k.pub_year
       JOIN COUNTRY_OUTPUT ob ON ob.iso2 = k.iso_b AND ob.pub_year = k.pub_year
WHERE  k.pub_year = 2025;
