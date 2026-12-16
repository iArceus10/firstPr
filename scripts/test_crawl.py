from firstpr.ingestion.crawler import iter_issues

q = 'label:"good first issue" is:issue state:open created:2026-12-01..2026-12-07'
count = sum(1 for _ in iter_issues(q))
print("fetched:", count)