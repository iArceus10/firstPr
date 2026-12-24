from datetime import datetime, timedelta, timezone
from firstpr.ingestion.github_client import run_query

BASE_Q = 'label:"good first issue" is:issue state:open'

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
        stateReason
        author { login }
        authorAssociation
        labels(first: 20) { nodes { name } }
        assignees { totalCount }
        comments(last:10) {
          totalCount
          nodes {
            id
            databaseId
            body
            createdAt
            authorAssociation
            author { login __typename }
          }
           
        }
        closedByPullRequestsReferences(first: 5, includeClosedPrs: true) {
          nodes {
            id
            databaseId
            number
            state
            merged
            createdAt
            closedAt
            mergedAt
            author { login }
          }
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

COUNT="""
query($q:String!) {
  search(query: $q,type: ISSUE, first:1) { issueCount }
}
"""

def count_issues(q: str) -> int:
    return run_query(COUNT, {"q":q})["search"]["issueCount"]

def _fmt(t:datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")

def window_query(base_q: str, start: datetime, end: datetime) -> str:
    return f"{base_q} created:{_fmt(start)}..{_fmt(end)}"

def slice_queries(base_q: str, start: datetime, end: datetime,
                  limit: int = 1000, newest_first: bool = False):
    q = window_query(base_q, start, end)   # replaces the old f-string line in slice_queries
    n = count_issues(q)
    if n == 0:
        return
    if n <= limit or (end - start) <= timedelta(minutes=1):
        yield q, n
        return
    mid = start + ((end - start) / 2)
    halves = [(start, mid), (mid, end)]
    if newest_first:
        halves.reverse()
    for a, b in halves:
        yield from slice_queries(base_q, a, b, limit, newest_first)


def iter_pages(q:str,max_pages:int=40):
    after=None
    for _ in range(max_pages):
        page=fetch_page(q,after)
        yield page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]


