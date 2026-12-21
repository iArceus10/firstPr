import os
import time
import httpx
from dotenv import load_dotenv

load_dotenv()

URL = "https://api.github.com/graphql"
RETRY_STATUS = {502, 503, 504}

class GitHubError(Exception):
    def __init__(self, errors):
        super().__init__(errors)
        self.errors = errors


def _only_not_found(errors) -> bool:
    return (
        isinstance(errors, list) and len(errors) > 0
        and all(isinstance(e, dict) and e.get("type") == "NOT_FOUND" for e in errors)
    )

def _wait_if_low(r: httpx.Response, floor: int = 20) -> None:
    remaining = r.headers.get("x-ratelimit-remaining")
    reset = r.headers.get("x-ratelimit-reset")
    if remaining is not None and reset is not None and int(remaining) < floor:
        sleep_for = max(int(reset) - int(time.time()), 0) + 1
        print(f"rate limit low ({remaining}), sleeping {sleep_for}s")
        time.sleep(sleep_for)

def run_query(query: str, variables: dict | None = None, max_retries: int = 4,
              allow_not_found: bool = False) -> dict:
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
            partial_ok = (
                allow_not_found
                and _only_not_found(body["errors"])
                and body.get("data") is not None
            )
            if not partial_ok:
                raise GitHubError(body["errors"])
            print(f"  warning: {len(body['errors'])} id(s) not found, returned as null")
        _wait_if_low(r)
        return body["data"]