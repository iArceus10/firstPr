from datetime import datetime, timedelta, timezone
from firstpr.ingestion.crawler import count_issues, slice_queries

BASE_Q = 'label:"good first issue" is:issue state:open'
end = datetime.now(timezone.utc)
for days in (3, 14, 60):
    start = end - timedelta(days=days)
    q = f"{BASE_Q} created:{start:%Y-%m-%dT%H:%M:%SZ}..{end:%Y-%m-%dT%H:%M:%SZ}"
    print(days, "days:", count_issues(q), "| slices:", len(list(slice_queries(BASE_Q, start, end))))