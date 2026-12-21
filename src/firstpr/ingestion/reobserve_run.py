from datetime import datetime, timezone
from firstpr.db.session import get_conn
from firstpr.ingestion.reobserve import fetch_by_ids
from firstpr.ingestion.store import store_issue

BATCH = 50


def reobserve(max_issues: int | None = None) -> int:
    observed_at = datetime.now(timezone.utc)
    done = 0
    missing = 0
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT node_id FROM issues WHERE state = 'OPEN' ORDER BY id"
        ).fetchall()
        ids = [r[0] for r in rows]
        if max_issues:
            ids = ids[:max_issues]
        for i in range(0, len(ids), BATCH):
            for node in fetch_by_ids(ids[i:i + BATCH]):
                if node:
                    store_issue(conn, node, observed_at)
                else:
                    missing += 1
            conn.commit()
            done += len(ids[i:i + BATCH])
            print("  re-observed so far:", done, "| not found:", missing)
    return done