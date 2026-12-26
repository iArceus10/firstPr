from firstpr.ingestion.store import store_issue


class FakeConn:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params=None):
        self.calls.append((sql, params))


def make_issue(prs):
    return {
        "id": "I_1", "databaseId": 1, "number": 7, "title": "t", "body": "b",
        "state": "OPEN", "locked": False, "createdAt": "2026-12-01T00:00:00Z",
        "updatedAt": "2026-12-02T00:00:00Z", "closedAt": None, "stateReason": None,
        "author": None, "authorAssociation": "NONE",
        "labels": {"nodes": [{"name": "good first issue"}]},
        "assignees": {"totalCount": 0},
        "comments": {"totalCount": 0, "nodes": []},
        "closedByPullRequestsReferences": {"nodes": prs},
        "repository": {"id": "R_1", "databaseId": 9, "nameWithOwner": "a/b",
                       "isArchived": False, "stargazerCount": 5,
                       "pushedAt": None, "primaryLanguage": None},
    }


def pr(pr_id, state, merged):
    return {"id": f"PR_{pr_id}", "databaseId": pr_id, "number": pr_id, "state": state,
            "merged": merged, "createdAt": "2026-12-03T00:00:00Z",
            "closedAt": None, "mergedAt": None, "author": None}


def test_pr_rows_and_snapshot_counts():
    conn = FakeConn()
    store_issue(conn, make_issue([pr(10, "OPEN", False), pr(11, "MERGED", True)]), "2026-12-21")
    pr_calls = [c for c in conn.calls if "issue_pull_requests" in c[0]]
    assert len(pr_calls) == 2
    snap = [c for c in conn.calls if "issue_snapshots" in c[0]][0][1]
    assert (snap["linked"], snap["open_prs"], snap["merged_prs"]) == (2, 1, 1)
    assert snap["reason"] is None


def test_no_prs():
    conn = FakeConn()
    store_issue(conn, make_issue([]), "2026-12-21")
    assert not [c for c in conn.calls if "issue_pull_requests" in c[0]]


def test_snapshot_records_locked_and_archived():
    conn = FakeConn()
    issue = make_issue([])
    issue["locked"] = True
    store_issue(conn, issue, "2026-12-25")
    snap = [c for c in conn.calls if "issue_snapshots" in c[0]][0][1]
    assert (snap["locked"], snap["is_archived"]) == (True, False)

def test_snapshot_records_stars_and_pushed_at():
    conn = FakeConn()
    issue = make_issue([])
    issue["repository"]["pushedAt"] = "2026-12-20T00:00:00Z"
    store_issue(conn, issue, "2026-12-27")
    sql, snap = [c for c in conn.calls if "issue_snapshots" in c[0]][0]
    assert "stargazer_count" in sql and "pushed_at" in sql
    assert (snap["stars"], snap["pushed"]) == (5, "2026-12-20T00:00:00Z")

def test_records_title_and_body():
    conn = FakeConn()
    store_issue(conn, make_issue([]), "2026-12-27")
    calls = [p for sql, p in conn.calls if "record_issue_text" in sql]
    assert calls == [{"id": 1, "observed_at": "2026-12-27", "title": "t", "body": "b"}]