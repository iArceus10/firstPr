from datetime import datetime, timezone

from firstpr.ingestion import crawler

FMT = "%Y-%m-%dT%H:%M:%SZ"


def fake_count(q):
    a, b = q.split("created:")[1].split("..")
    span = datetime.strptime(b, FMT) - datetime.strptime(a, FMT)
    return 1500 if span.total_seconds() > 12 * 3600 else 700


def test_slice_order(monkeypatch):
    monkeypatch.setattr(crawler, "count_issues", fake_count)
    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    end = datetime(2026, 12, 3, tzinfo=timezone.utc)

    q, _ = next(crawler.slice_queries("x", start, end))
    assert q.endswith("2026-12-01T00:00:00Z..2026-12-01T12:00:00Z")

    q, _ = next(crawler.slice_queries("x", start, end, newest_first=True))
    assert q.endswith("2026-12-02T12:00:00Z..2026-12-03T00:00:00Z")