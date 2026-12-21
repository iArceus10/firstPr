import pytest
from firstpr.ingestion import github_client
from firstpr.ingestion.github_client import GitHubError, run_query


class FakeResp:
    status_code = 200
    headers = {}

    def __init__(self, body):
        self._body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self._body


def patch_post(monkeypatch, body):
    monkeypatch.setenv("GITHUB_TOKEN", "x")
    monkeypatch.setattr(github_client.httpx, "post", lambda *a, **k: FakeResp(body))


NF = {"type": "NOT_FOUND", "path": ["nodes", 1]}
PARTIAL = {"data": {"nodes": [{"id": "a"}, None]}, "errors": [NF]}


def test_partial_returned_when_allowed(monkeypatch):
    patch_post(monkeypatch, PARTIAL)
    assert run_query("q", allow_not_found=True)["nodes"] == [{"id": "a"}, None]


def test_not_found_raises_by_default(monkeypatch):
    patch_post(monkeypatch, PARTIAL)
    with pytest.raises(GitHubError):
        run_query("q")


def test_mixed_errors_still_raise(monkeypatch):
    body = {"data": {"nodes": []}, "errors": [NF, {"type": "RATE_LIMITED"}]}
    patch_post(monkeypatch, body)
    with pytest.raises(GitHubError):
        run_query("q", allow_not_found=True)