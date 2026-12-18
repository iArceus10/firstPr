from firstpr.db.session import get_conn

QUERY = """
SELECT i.id, i.state, i.locked, i.assignee_count, i.comment_count, i.created_at,
       r.is_archived AS repo_archived,
       s.open_pr_count AS latest_open_pr_count
FROM issues i
JOIN repos r ON r.id = i.repo_id
LEFT JOIN LATERAL (
    SELECT open_pr_count
    FROM issue_snapshots
    WHERE issue_id = i.id
    ORDER BY observed_at DESC
    LIMIT 1
) s ON TRUE
"""


def load_issues() -> list[dict]:
    with get_conn() as conn:
        cur = conn.execute(QUERY)
        cols = [d.name for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]