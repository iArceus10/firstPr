def reject_reason(row: dict) -> str | None:
    if row["state"] != "OPEN":
        return "closed"
    if row["repo_archived"]:
        return "archived_repo"
    if row["locked"]:
        return "locked"
    if (row.get("latest_open_pr_count") or 0) > 0:
        return "open_pr"
    return None