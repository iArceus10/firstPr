BEGIN;
INSERT INTO repos (id, node_id, full_name) VALUES (-1, 'R_test', 'test/repo');
INSERT INTO issues (id, node_id, repo_id, number, title, state, created_at, updated_at, comment_count, assignee_count)
VALUES (-1, 'I_test', -1, 1, 't', 'OPEN', '2000-01-01+00', '2000-02-01+00', 99, 9);
INSERT INTO issue_snapshots (issue_id, observed_at, state, comment_count, assignee_count, open_pr_count)
VALUES (-1, '2000-01-11+00', 'OPEN', 3, 1, 0);
INSERT INTO issue_pull_requests (issue_id, pr_id, pr_number, state, merged, created_at, closed_at)
VALUES (-1, -1, 1, 'CLOSED', false, '2000-01-02+00', '2000-01-05+00'),
       (-1, -2, 2, 'CLOSED', false, '2000-01-03+00', '2000-01-20+00'),
       (-1, -3, 3, 'MERGED', true,  '2000-01-04+00', '2000-01-06+00');

SELECT CASE WHEN EXISTS (
    SELECT 1 FROM anchor_features
    WHERE issue_id = -1 AND age_days = 10 AND comment_count = 3
      AND assignee_count = 1 AND closed_unmerged_pr_count = 1
) THEN 'ok' ELSE 'FAIL' END AS features_as_of_t;
INSERT INTO comments (id, node_id, issue_id, author_type, created_at)
VALUES (-1, 'C_t1', -1, 'User', '2000-01-07+00'),
       (-2, 'C_t2', -1, 'Bot',  '2000-01-10+00'),
       (-3, 'C_t3', -1, 'User', '2000-01-12+00');

SELECT CASE WHEN EXISTS (
    SELECT 1 FROM anchor_features
    WHERE issue_id = -1 AND days_since_human_comment = 4
) THEN 'ok' ELSE 'FAIL' END AS human_recency;
UPDATE issues SET author_association = 'OWNER' WHERE id = -1;

SELECT CASE WHEN EXISTS (
    SELECT 1 FROM anchor_features
    WHERE issue_id = -1 AND author_association = 'OWNER'
) THEN 'ok' ELSE 'FAIL' END AS issue_author_association;
INSERT INTO issue_texts (issue_id, observed_at, title, body)
VALUES (-1, '2000-01-05+00', 't', 'old'),
       (-1, '2000-01-10+00', 't', E'- [ ] a\n- [x] b\nsee src/app.py and Node.js'),
       (-1, '2000-01-15+00', 't', 'later');

SELECT CASE WHEN EXISTS (
    SELECT 1 FROM anchor_features
    WHERE issue_id = -1 AND body_length = 42
      AND checkbox_count = 2 AND file_path_count = 1
) THEN 'ok' ELSE 'FAIL' END AS body_as_of_t;

DELETE FROM issue_texts WHERE issue_id = -1 AND observed_at < '2000-01-11+00';
INSERT INTO issue_texts (issue_id, observed_at, title, body)
VALUES (-1, '2000-01-20+00', 't', 'even later');

SELECT CASE WHEN EXISTS (
    SELECT 1 FROM anchor_features WHERE issue_id = -1 AND body_length = 5
) THEN 'ok' ELSE 'FAIL' END AS body_fallback_earliest;
UPDATE repos SET primary_language = 'Go', stargazer_count = 999 WHERE id = -1;

SELECT CASE WHEN EXISTS (
    SELECT 1 FROM anchor_features
    WHERE issue_id = -1 AND stars IS NULL AND days_since_push IS NULL
) THEN 'ok' ELSE 'FAIL' END AS repo_unrecorded_is_null;

UPDATE issue_snapshots SET stargazer_count = 7, pushed_at = '2000-01-05+00'
WHERE issue_id = -1;

SELECT CASE WHEN EXISTS (
    SELECT 1 FROM anchor_features
    WHERE issue_id = -1 AND primary_language = 'Go'
      AND stars = 7 AND days_since_push = 6
) THEN 'ok' ELSE 'FAIL' END AS repo_features;
ROLLBACK;