from firstpr.models.baselines import fewest_claims


def row(i, assignees=0, comments=0):
    return {"id": i, "assignee_count": assignees, "comment_count": comments}


def test_ties_ignore_input_order():
    rows = [row(i) for i in range(10)]
    assert fewest_claims(rows) == fewest_claims(rows[::-1])


def test_claims_beat_tie_break():
    rows = [row(1, assignees=1), row(2, comments=5), row(3)]
    assert [r["id"] for r in fewest_claims(rows)] == [3, 2, 1]