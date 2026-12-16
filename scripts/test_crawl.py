from datetime import datetime, timezone
from firstpr.ingestion.crawler import slice_queries

base = 'label:"good first issue" is:issue state:open'
start = datetime(2026, 12, 1, tzinfo=timezone.utc)
end = datetime(2026, 12, 2, tzinfo=timezone.utc)

total = 0
for q, n in slice_queries(base, start, end):
    print(n, q)
    total += n
print("slices total:", total)