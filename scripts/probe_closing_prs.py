from firstpr.ingestion.github_client import run_query

Q = """
query($q:String!) {
  search(query:$q, type:ISSUE, first:10) {
    nodes { ... on Issue {
      number
      repository { nameWithOwner }
      a: closedByPullRequestsReferences(first:5) { nodes { number state merged } }
      b: closedByPullRequestsReferences(first:5, includeClosedPrs:true) { nodes { number state merged } }
    } }
  }
}
"""
res = run_query(Q, {"q": 'is:issue is:closed linked:pr label:"good first issue"'})
for n in res["search"]["nodes"]:
    print(n["repository"]["nameWithOwner"], n["number"],
          "default:", n["a"]["nodes"], "| closed:", n["b"]["nodes"])