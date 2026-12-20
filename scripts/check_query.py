from firstpr.ingestion.crawler import fetch_page

page = fetch_page('label:"good first issue" is:issue state:open', None)
print("nodes:", len(page["nodes"]))
for n in page["nodes"]:
    prs = n["closedByPullRequestsReferences"]["nodes"]
    if prs:
        print(n["repository"]["nameWithOwner"], n["number"], n["stateReason"], prs)