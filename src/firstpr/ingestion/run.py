from datetime import datetime, timezone
from firstpr.db.session import get_conn
from firstpr.ingestion.crawler import slice_queries, iter_pages
from firstpr.ingestion.store import store_issue

def crawl(base_q: str, start, end, max_issues: int | None = None) -> int:
    observed_at = datetime.now(timezone.utc)
    seen = 0
    with get_conn() as conn:
        for q, n in slice_queries(base_q, start, end):
            print(f"slice: {n} issues | {q}")
            for nodes in iter_pages(q):
                for node in nodes:
                    if node:
                        store_issue(conn, node, observed_at)
                conn.commit()
                seen += len(nodes)
                print("  stored so far:", seen)
                if max_issues and seen >= max_issues:
                    return seen
    return seen