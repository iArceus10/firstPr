from datetime import datetime, timezone
from firstpr.db.session import get_conn
from firstpr.ingestion.crawler import fetch_page
from firstpr.ingestion.store import store_issue

q = 'label:"good first issue" is:issue state:open created:2026-12-01T00:00:00Z..2026-12-01T00:30:00Z'
page = fetch_page(q)
now = datetime.now(timezone.utc)

with get_conn() as conn:
    for n in page["nodes"]:
        if n:
            store_issue(conn, n, now)
    for t in ("repos", "issues", "issue_snapshots"):
        print(t, conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0])