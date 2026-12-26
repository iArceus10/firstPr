#UPSERT REPO
UPSERT_REPO="""
INSERT INTO repos (id,node_id,full_name, primary_language,stargazer_count,is_archived,pushed_at)
VALUES (%(id)s, %(node_id)s, %(full_name)s,%(lang)s,%(stars)s,%(archived)s,%(pushed)s)
ON CONFLICT (id) DO UPDATE SET
    full_name=EXCLUDED.full_name,
    primary_language=EXCLUDED.primary_language,
    stargazer_count=EXCLUDED.stargazer_count,
    is_archived=EXCLUDED.is_archived,
    pushed_at=EXCLUDED.pushed_at,
    last_seen_at=now()
"""

UPSERT_ISSUE = """
INSERT INTO issues(id,node_id,repo_id,number,title,body,state,locked,author_login,author_association,created_at,updated_at,closed_at,comment_count,assignee_count,labels)
VALUES (%(id)s,%(node_id)s,%(repo_id)s,%(number)s,%(title)s,%(body)s,%(state)s,%(locked)s,%(author)s,%(assoc)s,%(created)s,%(updated)s,%(closed)s,%(comments)s,%(assignees)s,%(labels)s::text[])
ON CONFLICT (id) DO UPDATE SET
    title=EXCLUDED.title,
    body=EXCLUDED.body,
    state=EXCLUDED.state,
    locked=EXCLUDED.locked,
    updated_at=EXCLUDED.updated_at,
    closed_at=EXCLUDED.closed_at,
    comment_count=EXCLUDED.comment_count,
    assignee_count=EXCLUDED.assignee_count,
    labels=EXCLUDED.labels,
    last_seen_at=now()
"""

INSERT_SNAPSHOT="""
INSERT INTO issue_snapshots(issue_id, observed_at, state, comment_count, assignee_count,linked_pr_count, open_pr_count, merged_pr_count, state_reason, labels, locked, is_archived,stargazer_count, pushed_at)
VALUES (%(id)s, %(observed_at)s, %(state)s, %(comments)s, %(assignees)s,%(linked)s, %(open_prs)s, %(merged_prs)s, %(reason)s, %(labels)s::text[], %(locked)s, %(is_archived)s, %(stars)s, %(pushed)s)
ON CONFLICT (issue_id,observed_at) DO NOTHING
"""

UPSERT_COMMENT="""
INSERT INTO comments (id, node_id, issue_id, author_login, author_type, author_association, body,created_at)
VALUES (%(id)s,%(node_id)s,%(issue_id)s,%(author)s,%(author_type)s,%(assoc)s,%(body)s,%(created)s)
ON CONFLICT (id) DO NOTHING
"""

UPSERT_PR="""
INSERT INTO issue_pull_requests (issue_id, pr_id, pr_number, state, merged, created_at, closed_at, merged_at, author_login)
VALUES (%(issue_id)s, %(pr_id)s, %(number)s, %(state)s, %(merged)s, %(created)s, %(closed)s, %(merged_at)s, %(author)s)
ON CONFLICT (issue_id, pr_id) DO UPDATE SET
    state=EXCLUDED.state,
    merged=EXCLUDED.merged,
    closed_at=EXCLUDED.closed_at,
    merged_at=EXCLUDED.merged_at,
    last_seen_at=now()
"""

RECORD_TEXT = "SELECT record_issue_text(%(id)s, %(observed_at)s, %(title)s, %(body)s)"

def store_issue(conn, n: dict, observed_at) -> None:
    r = n["repository"]
    prs = n["closedByPullRequestsReferences"]["nodes"]
    labels = [l["name"] for l in n["labels"]["nodes"]]

    conn.execute(UPSERT_REPO, {
        "id": r["databaseId"], "node_id": r["id"], "full_name": r["nameWithOwner"],
        "lang": (r["primaryLanguage"] or {}).get("name"),
        "stars": r["stargazerCount"], "archived": r["isArchived"], "pushed": r["pushedAt"],
    })
    conn.execute(UPSERT_ISSUE, {
        "id": n["databaseId"], "node_id": n["id"], "repo_id": r["databaseId"],
        "number": n["number"], "title": n["title"], "body": n["body"],
        "state": n["state"], "locked": n["locked"],
        "author": (n["author"] or {}).get("login"), "assoc": n["authorAssociation"],
        "created": n["createdAt"], "updated": n["updatedAt"], "closed": n["closedAt"],
        "comments": n["comments"]["totalCount"], "assignees": n["assignees"]["totalCount"],
        "labels": labels,
    })
    conn.execute(RECORD_TEXT, {
        "id": n["databaseId"], "observed_at": observed_at,
        "title": n["title"], "body": n["body"],
    })
    for c in n["comments"]["nodes"]:
        a=c["author"] or {}
        conn.execute(UPSERT_COMMENT, {
            "id": c["databaseId"],"node_id":c["id"], "issue_id":n["databaseId"],
            "author":a.get("login"),"author_type":a.get("__typename"),
            "assoc":c["authorAssociation"],"body":c["body"],"created":c["createdAt"],
        })

    for p in prs:
        conn.execute(UPSERT_PR, {
            "issue_id": n["databaseId"], "pr_id": p["databaseId"], "number": p["number"],
            "state": p["state"], "merged": p["merged"], "created": p["createdAt"],
            "closed": p["closedAt"], "merged_at": p["mergedAt"],
            "author": (p["author"] or {}).get("login"),
        })
    conn.execute(INSERT_SNAPSHOT, {
        "id": n["databaseId"], "observed_at": observed_at, "state": n["state"],
        "comments": n["comments"]["totalCount"], "assignees": n["assignees"]["totalCount"],
        "linked": len(prs), "open_prs": sum(1 for p in prs if p["state"] == "OPEN"),
        "merged_prs": sum(1 for p in prs if p["merged"]),
        "reason": n.get("stateReason"),
        "labels": labels,
        "locked": n["locked"], "is_archived": r["isArchived"],
        "stars": r["stargazerCount"], "pushed": r["pushedAt"],
    })
