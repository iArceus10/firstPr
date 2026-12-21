from firstpr.ingestion.crawler import SEARCH
from firstpr.ingestion.github_client import run_query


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
    return run_query(BY_IDS, {"ids": ids}, allow_not_found=True)["nodes"]