-- Author: Lokmane AMARI
-- =====================================================================
-- 03_queries.sql  -  Demonstration queries (Oracle Live SQL)
-- Each query is preceded by the question it answers and the SQL concept used.
-- =====================================================================

-- Q1. Selection + projection + ORDER BY + FETCH FIRST
--     The 10 most cited publications since 2022.
SELECT title, pub_year, cited_by_count
FROM   PUBLICATIONS
WHERE  pub_year >= 2022
ORDER  BY cited_by_count DESC
FETCH  FIRST 10 ROWS ONLY;

-- Q2. JOIN + GROUP BY + aggregates
--     For each seed researcher: publications collected, total and average citations.
SELECT r.full_name,
       COUNT(*)                    AS n_publications,
       SUM(p.cited_by_count)       AS total_citations,
       ROUND(AVG(p.cited_by_count),1) AS avg_citations
FROM   RESEARCHERS r
       JOIN AUTHORSHIPS  a ON a.researcher_id  = r.researcher_id
       JOIN PUBLICATIONS p ON p.publication_id = a.publication_id
WHERE  r.is_seed = 'Y'
GROUP  BY r.full_name
ORDER  BY total_citations DESC;

-- Q3. GROUP BY + HAVING
--     Venues that published at least 3 of the collected papers.
SELECT v.name AS venue, v.publisher, COUNT(*) AS n_papers
FROM   VENUES v JOIN PUBLICATIONS p ON p.venue_id = v.venue_id
GROUP  BY v.name, v.publisher
HAVING COUNT(*) >= 3
ORDER  BY n_papers DESC;

-- Q4. Self-join (aliases on the same table): co-authorship network
--     How many papers each pair of seed researchers wrote together.
SELECT r1.full_name AS researcher_1, r2.full_name AS researcher_2,
       COUNT(*) AS joint_papers
FROM   AUTHORSHIPS a1
       JOIN AUTHORSHIPS a2 ON a1.publication_id = a2.publication_id
                          AND a1.researcher_id  < a2.researcher_id
       JOIN RESEARCHERS r1 ON r1.researcher_id = a1.researcher_id
       JOIN RESEARCHERS r2 ON r2.researcher_id = a2.researcher_id
WHERE  r1.is_seed = 'Y' AND r2.is_seed = 'Y'
GROUP  BY r1.full_name, r2.full_name
ORDER  BY joint_papers DESC;

-- Q5. Nested query with >= ALL
--     The most cited publication of the database.
SELECT title, cited_by_count
FROM   PUBLICATIONS
WHERE  cited_by_count >= ALL (SELECT cited_by_count FROM PUBLICATIONS);

-- Q6. NOT EXISTS (negation, correlated subquery)
--     Co-authors of Vincenzo Moscato who never wrote a paper with Flora Amato.
SELECT DISTINCT r.full_name
FROM   RESEARCHERS r
       JOIN AUTHORSHIPS a  ON a.researcher_id = r.researcher_id
       JOIN AUTHORSHIPS am ON am.publication_id = a.publication_id
       JOIN RESEARCHERS m  ON m.researcher_id = am.researcher_id
WHERE  m.full_name = 'Vincenzo Moscato'
  AND  r.full_name NOT IN ('Vincenzo Moscato', 'Flora Amato')
  AND  NOT EXISTS (SELECT *
                   FROM   AUTHORSHIPS x
                          JOIN AUTHORSHIPS y ON y.publication_id = x.publication_id
                          JOIN RESEARCHERS f ON f.researcher_id  = y.researcher_id
                   WHERE  x.researcher_id = r.researcher_id
                     AND  f.full_name = 'Flora Amato')
ORDER  BY r.full_name;

-- Q7. Correlated subquery
--     Papers cited more than the average of the papers in the same scientific field.
SELECT p.title, t.field_name, p.cited_by_count
FROM   PUBLICATIONS p JOIN TOPICS t ON t.topic_name = p.topic_name
WHERE  p.cited_by_count > (SELECT AVG(p2.cited_by_count)
                           FROM   PUBLICATIONS p2 JOIN TOPICS t2 ON t2.topic_name = p2.topic_name
                           WHERE  t2.field_name = t.field_name)
ORDER  BY t.field_name, p.cited_by_count DESC;

-- Q8. LEFT OUTER JOIN (dangling tuples kept)
--     Number of authorships per institution. Thanks to the LEFT JOIN an
--     institution without any authorship would still appear with count 0.
SELECT i.name, i.country_code, COUNT(a.publication_id) AS n_authorships
FROM   INSTITUTIONS i LEFT JOIN AUTHORSHIPS a ON a.institution_id = i.institution_id
GROUP  BY i.name, i.country_code
ORDER  BY n_authorships DESC, i.name;

-- Q9. EXISTS: international collaborations
--     Publications with at least one author affiliated outside Italy.
SELECT p.title, p.pub_year
FROM   PUBLICATIONS p
WHERE  EXISTS (SELECT *
               FROM   AUTHORSHIPS a JOIN INSTITUTIONS i ON i.institution_id = a.institution_id
               WHERE  a.publication_id = p.publication_id
                 AND  i.country_code <> 'IT')
ORDER  BY p.pub_year;

-- Q10. Set operator INTERSECT
--      Research topics shared by Vincenzo Moscato and Flora Amato.
SELECT p.topic_name
FROM   PUBLICATIONS p JOIN AUTHORSHIPS a ON a.publication_id = p.publication_id
       JOIN RESEARCHERS r ON r.researcher_id = a.researcher_id
WHERE  r.full_name = 'Vincenzo Moscato'
INTERSECT
SELECT p.topic_name
FROM   PUBLICATIONS p JOIN AUTHORSHIPS a ON a.publication_id = p.publication_id
       JOIN RESEARCHERS r ON r.researcher_id = a.researcher_id
WHERE  r.full_name = 'Flora Amato';

-- Q11. Multivalued attribute table: most frequent keywords
SELECT keyword, COUNT(*) AS n_papers
FROM   PUBLICATION_KEYWORDS
GROUP  BY keyword
HAVING COUNT(*) >= 3
ORDER  BY n_papers DESC, keyword;

-- Q12. Using the VIEW (external schema)
--      Number of publications and citations per scientific field.
SELECT field_name, COUNT(*) AS n_papers, SUM(cited_by_count) AS citations
FROM   V_PUBLICATION_DETAILS
GROUP  BY field_name
ORDER  BY n_papers DESC;

-- Q13. Trigger demonstration (TRG_CITATION_LOG)
--      Simulate a new crawl that finds updated citation counts.
UPDATE PUBLICATIONS SET cited_by_count = cited_by_count + 5
WHERE  publication_id = 'W3083961251';
SELECT * FROM CITATION_LOG;

-- Q14. Trigger demonstration (TRG_ONE_FIRST_AUTHOR): this INSERT is rejected
--      with ORA-20001 because W3083961251 already has a first author.
INSERT INTO AUTHORSHIPS VALUES ('W3083961251', 'A5056262036', 'first', 'I71267560');

-- Q15. Referential integrity: this INSERT is rejected (unknown researcher)
INSERT INTO AUTHORSHIPS VALUES ('W3083961251', 'A0000000000', 'middle', NULL);
