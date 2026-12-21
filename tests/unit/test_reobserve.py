from firstpr.ingestion import reobserve


def test_fetch_by_ids_allows_not_found(monkeypatch):
    seen = {}

    def fake(q, v, **kw):
        seen["kw"] = kw
        return {"nodes": [{"id": "a"}, None]}

    monkeypatch.setattr(reobserve, "run_query", fake)
    assert reobserve.fetch_by_ids(["a", "bad"]) == [{"id": "a"}, None]
    assert seen["kw"] == {"allow_not_found": True}