from firstpr.ingestion.crawler import SEARCH
from firstpr.ingestion.github_client import run_query, GitHubError


# Reuse the exact field selection from SEARCH: everything between
# "... on Issue {" and the matching closing brace.
_start = SEARCH.index("... on Issue {")
_end = SEARCH.rindex("}\n  }\n}")
ISSUE_FIELDS = SEARCH[_start:_end]

BY_IDS = f"""
query($ids: [ID!]!) {{
  nodes(ids: $ids) {{
    {ISSUE_FIELDS}
  }}
}}
"""


def fetch_by_ids(ids: list[str]) -> list:
    try:
        return run_query(BY_IDS, {"ids": ids})["nodes"]
    except GitHubError as e:
        errs = e.args[0] if e.args else []
        only_not_found = (
            isinstance(errs, list) and errs
            and all(isinstance(x, dict) and x.get("type") == "NOT_FOUND" for x in errs)
        )
        if not only_not_found:
            raise
        if len(ids) == 1:
            return [None]
        out = []
        for one in ids:
            out.extend(fetch_by_ids([one]))
        return out