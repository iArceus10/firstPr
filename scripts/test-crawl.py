from firstpr.ingestion.crawler import fetch_page

q='label:"good first issue" is:issue state:open created:2026-12-01..2026-12-07'
page=fetch_page(q)
print("issueCount:", page["issueCount"], "| hasNext:", page["pageInfo"]["hasNextPage"])
for n in page["nodes"][:3]:
    print(n["repository"]["nameWithOwner"],n["number"],n["state"],n["assignees"]["totalCount"],n["closedByPullRequestsReferences"]["nodes"])
