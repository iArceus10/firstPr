SET timezone = 'UTC';
SELECT max(observed_at) AS latest_obs FROM issue_snapshots;

SELECT a.anchor_day,
       count(*)       AS anchors,
       count(l.t)     AS mature,
       count(l.ghost) AS labeled,
       sum(l.ghost)   AS positives,
       min(a.t)       AS first_t,
       max(a.t)       AS last_t
FROM anchors a
LEFT JOIN anchor_labels('7 days') l
       ON l.issue_id = a.issue_id AND l.t = a.t
GROUP BY a.anchor_day
ORDER BY a.anchor_day;