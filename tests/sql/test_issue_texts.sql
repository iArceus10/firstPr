BEGIN;
INSERT INTO repos (id, node_id, full_name) VALUES (-1, 'R_test', 'test/repo');
INSERT INTO issues (id, node_id, repo_id, number, title, state, created_at, updated_at)
VALUES (-1, 'I_test', -1, 1, 'a', 'OPEN', '2000-01-01', '2000-01-01');

SELECT record_issue_text(-1, '2000-01-01', 'a', NULL);
SELECT record_issue_text(-1, '2000-01-02', 'a', NULL);
SELECT record_issue_text(-1, '2000-01-03', 'a', 'body');
SELECT record_issue_text(-1, '2000-01-04', 'b', 'body');
SELECT record_issue_text(-1, '2000-01-05', 'a', 'body');

SELECT CASE WHEN array_agg(to_char(observed_at, 'DD') ORDER BY observed_at)
              = ARRAY['01','03','04','05'] THEN 'ok' ELSE 'FAIL' END AS only_changes_stored
FROM issue_texts WHERE issue_id = -1;
ROLLBACK;