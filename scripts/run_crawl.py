from datetime import datetime, timezone
from firstpr.ingestion.run import crawl

base = 'label:"good first issue" is:issue state:open'
start = datetime(2026, 12, 1, tzinfo=timezone.utc)
end = datetime(2026, 12, 2, tzinfo=timezone.utc)

print("total:", crawl(base, start, end, max_issues=100))