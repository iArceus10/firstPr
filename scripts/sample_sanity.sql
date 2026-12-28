CREATE TABLE sanity_sample AS
WITH first_anchor AS (
  SELECT DISTINCT ON (issue_id) issue_id, t, ghost
  FROM anchor_labels('7 days')
  WHERE ghost IS NOT NULL
  ORDER BY issue_id, t
), capped AS (
  SELECT f.*, row_number() OVER (
           PARTITION BY i.repo_id, f.ghost
           ORDER BY md5(f.issue_id::text)) AS rn
  FROM first_anchor f JOIN issues i ON i.id = f.issue_id

), picked AS (
  SELECT issue_id, t, ghost, row_number() OVER (
           PARTITION BY ghost ORDER BY md5(issue_id::text)) AS pick
  FROM capped WHERE rn <= 2
)
SELECT issue_id, t, ghost FROM picked WHERE pick <= 25;