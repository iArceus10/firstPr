import os, json, httpx
from dotenv import load_dotenv

load_dotenv()

QUERY="""
query {
  search(query: "label:\\"good first issue\\" state:open is:issue linked:pr", type: ISSUE, first: 5) {
    nodes {
      ... on Issue {
        number
        id
        databaseId
        title
        body
        state
        locked
        createdAt
        updatedAt
        author { login }
        labels(first: 10) { nodes { name } }
        assignees(first: 5) { totalCount }
        comments(last: 5) {
          totalCount
          nodes { createdAt authorAssociation author { login __typename } body id databaseId }
        }
        timelineItems(first: 20) {
          totalCount
          nodes { __typename }
        }
        repository {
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

r=httpx.post(
    "https://api.github.com/graphql",
    json={"query":QUERY},
    headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
)
r.raise_for_status()
for n in r.json()["data"]["search"]["nodes"]:
    print(n["repository"]["nameWithOwner"], "#", n["number"], "| assignees:", n["assignees"]["totalCount"],"|",n["updatedAt"],"|",n["comments"]["totalCount"])
    print("   ids:", n["id"], n["databaseId"], "| timeline:", n["timelineItems"]["totalCount"], [t["__typename"] for t in n["timelineItems"]["nodes"]])
    for c in n["comments"]["nodes"]:
        print("   ", c["author"]["__typename"],"|",c["authorAssociation"], "|", c["createdAt"], "|",c["databaseId"],"|", c["body"][:80].replace("\n", " "))
