import os
import httpx
from dotenv import load_dotenv

load_dotenv()

URL = "https://api.github.com/graphql"


class GitHubError(Exception):
    pass


def run_query(query: str, variables: dict | None = None) -> dict:
    r = httpx.post(
        URL,
        json={"query": query, "variables": variables or {}},
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
        timeout=30,
    )
    r.raise_for_status()
    body = r.json()
    if "errors" in body:
        raise GitHubError(body["errors"])
    return body["data"]