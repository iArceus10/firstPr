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
)