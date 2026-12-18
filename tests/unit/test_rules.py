from firstpr.filtering.rules import reject_reason

BASE={"state":"OPEN", "repo_archived":False, "locked":False,
      "latest_open_pr_count":0,"assignee_count":0}

def test_clean_issue_passes():
    assert reject_reason(BASE) is None

def test_closed():
    assert reject_reason({**BASE,"state":"CLOSED"})=="closed"

def test_archived_repo():
    assert reject_reason({**BASE, "repo_archived": True}) == "archived_repo"


def test_locked():
    assert reject_reason({**BASE, "locked": True}) == "locked"


def test_open_pr():
    assert reject_reason({**BASE, "latest_open_pr_count": 1}) == "open_pr"


def test_unchecked_pr_count_passes():
    assert reject_reason({**BASE, "latest_open_pr_count": None}) is None


def test_assignee_is_not_a_hard_rule():
    assert reject_reason({**BASE, "assignee_count": 2}) is None