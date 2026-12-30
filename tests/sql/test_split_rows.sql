BEGIN;
INSERT INTO repos (id, node_id, full_name)
SELECT -g, 'r' || g, 'fake/' || g FROM generate_series(1, 3) g;

INSERT INTO issues (id, node_id, repo_id, number, title, state, created_at, updated_at)
SELECT -g, 'i' || g, CASE WHEN g = 1 THEN -1 WHEN g IN (4, 5, 6) THEN -3 ELSE -2 END,
       g, 'x', 'OPEN', '2000-01-01+00', '2000-01-01+00'
FROM generate_series(1, 7) g;

INSERT INTO issue_snapshots (issue_id, observed_at, state, comment_count, assignee_count)
SELECT v.id, v.t::timestamptz, 'OPEN', 0, 0
FROM (VALUES (-1, '2000-01-10+00'), (-1, '2000-01-15+00'), (-1, '2000-01-21+00'),
             (-2, '2000-01-15+00'), (-3, '2000-01-21+00'), (-4, '2000-01-10+00'),
             (-5, '2000-01-10+00'), (-6, '2000-01-10+00'), (-7, '2000-01-26+00')) v(id, t);


CREATE TEMP TABLE got AS
SELECT * FROM split_rows('7 days', '2000-01-20+00', '2000-01-25+00', 2);

SELECT c.name, CASE WHEN c.got = c.want THEN 'ok' ELSE 'FAIL' END AS result, c.got, c.want
FROM (VALUES
  ('both sides: train only', (SELECT string_agg(split, ',') FROM got WHERE issue_id = -1), 'train'),
  ('gap only: dropped',      (SELECT count(*)::text FROM got WHERE issue_id = -2), '0'),
  ('test only',              (SELECT string_agg(split, ',') FROM got WHERE issue_id = -3), 'test'),
  ('cap of 2',               (SELECT count(*)::text FROM got WHERE issue_id IN (-4, -5, -6)), '2'),
  ('after test end',         (SELECT count(*)::text FROM got WHERE issue_id = -7), '0')
) c(name, got, want);
ROLLBACK;