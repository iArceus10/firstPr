import os
import time
import httpx
from dotenv import load_dotenv

load_dotenv()

URL = "https://api.github.com/graphql"
RETRY_STATUS = {502, 503, 504}

class GitHubError(Exception):
    pass

def _wait_if_low(r: httpx.Response, floor: int = 20) -> None:
    remaining = r.headers.get("x-ratelimit-remaining")
    reset = r.headers.get("x-ratelimit-reset")
    if remaining is not None and reset is not None and int(remaining) < floor:
        sleep_for = max(int(reset) - int(time.time()), 0) + 1
        print(f"rate limit low ({remaining}), sleeping {sleep_for}s")
        time.sleep(sleep_for)

def run_query(query: str, variables: dict | None = None, max_retries: int = 4) -> dict:
    for attempt in range(max_retries + 1):
        try:
            r = httpx.post(
                URL,
                json={"query": query, "variables": variables or {}},
                headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
                timeout=30,
            )
        except httpx.TransportError:
            if attempt == max_retries:
                raise
            time.sleep(2 ** attempt)
            continue

        if r.status_code in RETRY_STATUS:
            if attempt == max_retries:
                r.raise_for_status()
            time.sleep(2 ** attempt)
            continue

        r.raise_for_status()
        body = r.json()
        if "errors" in body:
            raise GitHubError(body["errors"])
        _wait_if_low(r)
        return body["data"]