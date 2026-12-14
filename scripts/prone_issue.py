import os, json, httpx
from dotenv import load_dotenv

load_dotenv()

QUERY = """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    issue(number: $number) {
      title
      state
      closedByPullRequestsReferences(first: 5) {
      nodes { number state merged url }
      }
      timelineItems(first: 50) {
        totalCount
        nodes { __typename }
      }
    }
  }
}
"""

variables = {"owner": "open-horizon-services", "name": "Getting-Started", "number": 7}

r = httpx.post(
    "https://api.github.com/graphql",
    json={"query": QUERY, "variables": variables},
    headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
)
r.raise_for_status()
data = r.json()
print(json.dumps(data, indent=2))