BEGIN;
INSERT INTO repos (id, node_id, full_name) VALUES (-1, 'test_r', 'test/test');
INSERT INTO issues (id, node_id, repo_id, number, title, state, created_at, updated_at, closed_at)
SELECT v.id, 'test_i' || v.id, -1, -v.id, 't', v.state, '2000-01-01+00', '2000-01-01+00', v.closed::timestamptz
FROM (VALUES (-1, 'CLOSED', '2000-01-10+00'),
             (-2, 'CLOSED', '2000-01-05+00'),
             (-3, 'CLOSED', '2000-01-10+00'),
             (-4, 'OPEN', NULL)) AS v(id, state, closed);
INSERT INTO issue_snapshots (issue_id, observed_at, state, comment_count, assignee_count)
SELECT id, '2000-01-01+00', 'OPEN', 0, 0 FROM issues WHERE id < 0;
INSERT INTO issue_pull_requests (issue_id, pr_id, pr_number, state, created_at)
VALUES (-3, -1, 1, 'OPEN', '2000-01-03+00');

SELECT issue_id, ghost, want, ghost IS NOT DISTINCT FROM want AS ok
FROM anchor_labels('7 days')
JOIN (VALUES (-1, 0), (-2, 1), (-3, 1), (-4, NULL::int)) AS e(issue_id, want) USING (issue_id)
ORDER BY issue_id DESC;
ROLLBACK;