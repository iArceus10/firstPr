BEGIN;
INSERT INTO repos (id, node_id, full_name) VALUES (-1, 'test_r', 'test/test');
INSERT INTO issues (id, node_id, repo_id, number, title, state, created_at, updated_at)
SELECT -g, 'test_i' || g, -1, g, 't', 'OPEN', '2000-01-01+00', '2000-01-01+00'
FROM generate_series(1, 5) AS g;
INSERT INTO issue_snapshots (issue_id, observed_at, state, comment_count, assignee_count, open_pr_count, locked, is_archived)
VALUES (-1, '2000-01-01 01:00+00', 'OPEN', 0, 0, NULL, NULL, NULL),
       (-2, '2000-01-01 01:00+00', 'OPEN', 0, 0, 1, false, false),
       (-3, '2000-01-01 01:00+00', 'OPEN', 0, 0, 0, true, false),
       (-4, '2000-01-01 01:00+00', 'OPEN', 0, 0, 0, false, true),
       (-5, '2000-01-01 01:00+00', 'OPEN', 0, 0, 1, false, false),
       (-5, '2000-01-01 02:00+00', 'OPEN', 0, 0, 0, false, false);

SELECT e.issue_id, a.issue_id IS NOT NULL AS got, e.want,
       (a.issue_id IS NOT NULL) = e.want AS ok
FROM (VALUES (-1, true), (-2, false), (-3, false), (-4, false), (-5, false)) AS e(issue_id, want)
LEFT JOIN anchors a USING (issue_id)
ORDER BY e.issue_id DESC;
ROLLBACK;