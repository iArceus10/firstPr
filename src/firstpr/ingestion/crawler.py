from firstpr.ingestion.github_client import run_query

SEARCH="""
query($q: String!, $after:String) {
  search(query:$q, type: ISSUE, first: 25, after: $after) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes {
      ... on Issue {
        id
        databaseId
        number
        title
        body
        state
        locked
        createdAt
        updatedAt
        closedAt
        author { login }
        authorAssociation
        labels(first: 20) { nodes { name } }
        assignees { totalCount }
        comments { totalCount }
        closedByPullRequestsReferences(first: 5) {
          nodes { number state merged }
        }
        repository {
          id
          databaseId
          nameWithOwner
          isArchived
          stargazerCount
          pushedAt
          primaryLanguage { name }
        }
      }
    }
  }
}
"""

def fetch_page(q: str, after: str | None = None) -> dict:
    return run_query(SEARCH, {"q":q, "after":after})["search"]

def iter_issues(q: str, max_pages: int=40):
    after = None
    for _ in range(max_pages):
        page=fetch_page(q,after)
        yield from page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]
