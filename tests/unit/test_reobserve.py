import pytest
from firstpr.ingestion import reobserve
from firstpr.ingestion.github_client import GitHubError


def test_not_found_batch_falls_back(monkeypatch):
    def fake(q, v):
        if "bad" in v["ids"]:
            raise GitHubError([{"type": "NOT_FOUND"}])
        return {"nodes": [{"id": i} for i in v["ids"]]}
    monkeypatch.setattr(reobserve, "run_query", fake)
    assert reobserve.fetch_by_ids(["a", "bad", "c"]) == [{"id": "a"}, None, {"id": "c"}]


def test_other_errors_still_raise(monkeypatch):
    def fake(q, v):
        raise GitHubError([{"type": "RATE_LIMITED"}])
    monkeypatch.setattr(reobserve, "run_query", fake)
    with pytest.raises(GitHubError):
        reobserve.fetch_by_ids(["a", "b"])