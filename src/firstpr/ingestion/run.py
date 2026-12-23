from datetime import datetime, timezone
from firstpr.db.session import get_conn
from firstpr.ingestion.crawler import slice_queries, iter_pages
from firstpr.ingestion.store import store_issue

def crawl(base_q: str, start, end, max_issues: int | None = None,
          per_slice: int | None = None, newest_first: bool = False) -> int:
    observed_at = datetime.now(timezone.utc)
    seen = 0
    with get_conn() as conn:
        for q, n in slice_queries(base_q, start, end, newest_first=newest_first):
            print(f"slice: {n} issues | {q}")
            in_slice = 0
            for nodes in iter_pages(q):
                for node in nodes:
                    if node:
                        store_issue(conn, node, observed_at)
                        seen += 1
                        in_slice += 1
                conn.commit()
                print("  stored so far:", seen)
                if max_issues and seen >= max_issues:
                    return seen
                if per_slice and in_slice >= per_slice:
                    break
    return seen

def check_discovery(window_count: int, discovered: int) -> None:
    if window_count > 0 and discovered == 0:
        raise RuntimeError(f"window has {window_count} issues but discovered 0")