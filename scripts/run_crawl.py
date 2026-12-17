from datetime import datetime, timezone, timedelta
from firstpr.ingestion.run import crawl

base = 'label:"good first issue" is:issue state:open'
days = ["2026-12-10", "2026-09-10", "2026-03-10", "2025-12-10", "2024-12-10"]

for d in days:
    start = datetime.fromisoformat(d).replace(tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    print(d, "->", crawl(base, start, end, max_issues=300))