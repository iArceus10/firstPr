import os, httpx
from dotenv import load_dotenv

load_dotenv()
#QUERY saves the request as text amd query { requests github to read only
#nodes opens the list of matching results from the record
QUERY = """
query {
  search(query: "label:\\"good first issue\\" state:open is:issue", type: ISSUE, first:5) {
    nodes {
      ... on Issue {
        title url createdAt
        comments { totalCount }
        repository { nameWithOwner }
      }
    }
  }
}
"""
r = httpx.post(
    "https://api.github.com/graphql",
    json={"query": QUERY},
    headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
)

r.raise_for_status()
for n in r.json()["data"]["search"]["nodes"]:
    print(n["repository"]["nameWithOwner"],"|",n["title"],"|",n["comments"]["totalCount"],"comments")
