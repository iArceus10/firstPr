CREATE TABLE IF NOT EXISTS repos (
    id BIGINT PRIMARY KEY,
    node_id TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    primary_language TEXT,
    stargazer_count INTEGER,
    is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    pushed_at TIMESTAMPTZ,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS issues (
    id                  BIGINT PRIMARY KEY,
    node_id             TEXT NOT NULL UNIQUE,
    repo_id             BIGINT NOT NULL REFERENCES repos(id),
    number              INTEGER NOT NULL,
    title               TEXT NOT NULL,
    body                TEXT,
    state               TEXT NOT NULL CHECK (state IN ('OPEN', 'CLOSED')),
    locked              BOOLEAN NOT NULL DEFAULT FALSE,
    author_login        TEXT,
    author_association  TEXT,
    created_at          TIMESTAMPTZ NOT NULL,
    updated_at          TIMESTAMPTZ NOT NULL,
    closed_at           TIMESTAMPTZ,
    comment_count       INTEGER NOT NULL DEFAULT 0,
    assignee_count      INTEGER NOT NULL DEFAULT 0,
    labels              TEXT[] NOT NULL DEFAULT '{}',
    first_seen_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (repo_id, number)
);

CREATE TABLE IF NOT EXISTS comments (
    id BIGINT PRIMARY KEY,
    node_id TEXT NOT NULL UNIQUE,
    issue_id BIGINT NOT NULL REFERENCES issues(id),
    author_login TEXT,
    author_type TEXT,
    author_association TEXT,
    body TEXT,
    created_at TIMESTAMPTZ NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS comments_issue_idx ON comments (issue_id, created_at);

CREATE TABLE IF NOT EXISTS issue_snapshots (
    issue_id BIGINT NOT NULL REFERENCES issues(id),
    observed_at TIMESTAMPTZ NOT NULL,
    state TEXT NOT NULL,
    comment_count INTEGER NOT NULL, 
    assignee_count INTEGER NOT NULL,
    linked_pr_count INTEGER, 
    open_pr_count INTEGER,
    labels TEXT[] NOT NULL DEFAULT '{}',
    PRIMARY KEY (issue_id, observed_at) 

);



CREATE TABLE IF NOT EXISTS issue_pull_requests (
    issue_id      BIGINT NOT NULL REFERENCES issues(id),
    pr_id         BIGINT NOT NULL,
    pr_number     INTEGER NOT NULL,
    state         TEXT NOT NULL CHECK (state IN ('OPEN', 'CLOSED', 'MERGED')),
    merged        BOOLEAN NOT NULL DEFAULT FALSE,
    created_at    TIMESTAMPTZ,
    closed_at     TIMESTAMPTZ,
    merged_at     TIMESTAMPTZ,
    author_login  TEXT,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (issue_id, pr_id)
);

CREATE INDEX IF NOT EXISTS issue_prs_issue_idx ON issue_pull_requests (issue_id);

ALTER TABLE issue_snapshots ADD COLUMN IF NOT EXISTS merged_pr_count INTEGER;
ALTER TABLE issue_snapshots ADD COLUMN IF NOT EXISTS state_reason TEXT;
ALTER TABLE issue_snapshots ADD COLUMN IF NOT EXISTS locked BOOLEAN;
ALTER TABLE issue_snapshots ADD COLUMN IF NOT EXISTS is_archived BOOLEAN;
ALTER TABLE issue_snapshots ADD COLUMN IF NOT EXISTS stargazer_count INTEGER;
ALTER TABLE issue_snapshots ADD COLUMN IF NOT EXISTS pushed_at TIMESTAMPTZ;

CREATE OR REPLACE VIEW anchors AS
SELECT issue_id, t, anchor_day
FROM (
    SELECT DISTINCT ON (s.issue_id, (s.observed_at AT TIME ZONE 'UTC')::date)
        s.issue_id,
        s.observed_at AS t,
        (s.observed_at AT TIME ZONE 'UTC')::date AS anchor_day,
        s.open_pr_count, s.locked, s.is_archived
    FROM issue_snapshots s
    WHERE s.state = 'OPEN'
    ORDER BY s.issue_id, (s.observed_at AT TIME ZONE 'UTC')::date, s.observed_at
) first_of_day
WHERE COALESCE(open_pr_count, 0) = 0
  AND locked IS NOT TRUE
  AND is_archived IS NOT TRUE;

CREATE OR REPLACE FUNCTION anchor_labels(w INTERVAL)
RETURNS TABLE (issue_id BIGINT, t TIMESTAMPTZ, ghost INTEGER) AS $$
  WITH latest AS (SELECT max(observed_at) AS m FROM issue_snapshots)
  SELECT a.issue_id, a.t,
    CASE
      WHEN EXISTS (SELECT 1 FROM issue_pull_requests p
                   WHERE p.issue_id = a.issue_id
                     AND p.created_at > a.t AND p.created_at <= a.t + w) THEN 1
      WHEN EXISTS (SELECT 1 FROM issues i
                   WHERE i.id = a.issue_id
                     AND i.closed_at > a.t AND i.closed_at <= a.t + w) THEN 1
      WHEN EXISTS (SELECT 1 FROM issues i
                   WHERE i.id = a.issue_id
                     AND i.closed_at > a.t + w) THEN 0                     
      WHEN EXISTS (SELECT 1 FROM issue_snapshots s
                   WHERE s.issue_id = a.issue_id AND s.state = 'OPEN'
                     AND s.observed_at >= a.t + w) THEN 0
    END AS ghost
  FROM anchors a, latest
  WHERE a.t + w <= latest.m
$$ LANGUAGE sql STABLE;

CREATE TABLE IF NOT EXISTS issue_texts (
    issue_id    BIGINT NOT NULL REFERENCES issues(id),
    observed_at TIMESTAMPTZ NOT NULL,
    title       TEXT NOT NULL,
    body        TEXT,
    PRIMARY KEY (issue_id, observed_at)
);

CREATE OR REPLACE FUNCTION record_issue_text(
    p_issue_id BIGINT, p_observed_at TIMESTAMPTZ, p_title TEXT, p_body TEXT)
RETURNS VOID AS $$
    INSERT INTO issue_texts (issue_id, observed_at, title, body)
    SELECT p_issue_id, p_observed_at, p_title, p_body
    WHERE NOT EXISTS (
        SELECT 1
        FROM (SELECT title, body FROM issue_texts
              WHERE issue_id = p_issue_id
              ORDER BY observed_at DESC LIMIT 1) latest
        WHERE latest.title = p_title
          AND latest.body IS NOT DISTINCT FROM p_body)
    ON CONFLICT (issue_id, observed_at) DO NOTHING
$$ LANGUAGE sql;

INSERT INTO issue_texts (issue_id, observed_at, title, body)
SELECT i.id, i.last_seen_at, i.title, i.body
FROM issues i
WHERE NOT EXISTS (SELECT 1 FROM issue_texts x WHERE x.issue_id = i.id);

CREATE OR REPLACE VIEW anchor_features AS
SELECT a.issue_id,
       a.t,
       EXTRACT(EPOCH FROM a.t - i.created_at) / 86400 AS age_days,
       s.comment_count,
       s.assignee_count,
       (SELECT count(*) FROM issue_pull_requests p
        WHERE p.issue_id = a.issue_id
          AND p.created_at <= a.t
          AND p.closed_at <= a.t
          AND NOT p.merged) AS closed_unmerged_pr_count,
       (SELECT EXTRACT(EPOCH FROM a.t - max(c.created_at)) / 86400
        FROM comments c
        WHERE c.issue_id = a.issue_id
          AND c.created_at <= a.t
          AND c.author_type IS DISTINCT FROM 'Bot') AS days_since_human_comment,
       i.author_association,
       COALESCE(length(txt.body), 0) AS body_length,
       regexp_count(COALESCE(txt.body, ''),
           '(^|\n)\s*[-*+] \[[ xX]\]') AS checkbox_count,
       regexp_count(COALESCE(txt.body, ''),
           '([\w.-]+/)+[\w.-]+\.(py|js|jsx|ts|tsx|java|go|rs|rb|php|c|h|cpp|cs|kt|swift|vue|svelte|html|css|md|json|yml|yaml|toml|sql|sh)\M') AS file_path_count,
       r.primary_language,
       s.stargazer_count AS stars,
       EXTRACT(EPOCH FROM a.t - s.pushed_at) / 86400 AS days_since_push           
FROM anchors a
JOIN issues i ON i.id = a.issue_id
JOIN repos r ON r.id = i.repo_id
JOIN issue_snapshots s ON s.issue_id = a.issue_id AND s.observed_at = a.t
LEFT JOIN LATERAL (
    SELECT x.body FROM issue_texts x
    WHERE x.issue_id = a.issue_id
    ORDER BY (x.observed_at <= a.t) DESC,
             CASE WHEN x.observed_at <= a.t THEN x.observed_at END DESC,
             x.observed_at
    LIMIT 1
) txt ON true;
CREATE OR REPLACE FUNCTION split_rows(
    w INTERVAL, p_cut TIMESTAMPTZ, p_test_end TIMESTAMPTZ, p_cap INTEGER DEFAULT 3)
RETURNS TABLE (issue_id BIGINT, t TIMESTAMPTZ, split TEXT, ghost INTEGER) AS $$
  WITH sided AS (
    SELECT a.issue_id, a.t,
           CASE WHEN a.t + w <= p_cut THEN 'train'
                WHEN a.t >= p_cut AND a.t < p_test_end THEN 'test'
           END AS split
    FROM anchors a
  ),
  members AS (
    SELECT s.issue_id,
           CASE WHEN bool_or(s.split = 'train') THEN 'train' ELSE 'test' END AS split
    FROM sided s
    WHERE s.split IS NOT NULL
    GROUP BY s.issue_id
  ),
  ranked AS (
    SELECT m.issue_id, m.split,
           row_number() OVER (
               PARTITION BY i.repo_id, m.split
               ORDER BY md5(m.issue_id::text || 'split-v1'), m.issue_id) AS rn
    FROM members m
    JOIN issues i ON i.id = m.issue_id
  )
  SELECT s.issue_id, s.t, s.split, l.ghost
  FROM ranked r
  JOIN sided s ON s.issue_id = r.issue_id AND s.split = r.split
  LEFT JOIN anchor_labels(w) l ON l.issue_id = s.issue_id AND l.t = s.t
  WHERE r.rn <= p_cap
$$ LANGUAGE sql STABLE;