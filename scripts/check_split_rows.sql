CREATE TEMP TABLE sr AS
SELECT * FROM split_rows('7 days', '2026-12-25 00:00+00', '2026-12-28 00:00+00');

SELECT split, count(*) AS anchors, count(DISTINCT issue_id) AS issues,
       count(ghost) AS labeled, sum(ghost) AS positives
FROM sr GROUP BY split;

SELECT count(*) AS issues_in_both
FROM (SELECT issue_id FROM sr GROUP BY issue_id HAVING count(DISTINCT split) > 1) x;