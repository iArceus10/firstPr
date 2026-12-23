from datetime import datetime, timedelta, timezone

from firstpr.ingestion.crawler import BASE_Q, count_issues, _fmt
from firstpr.ingestion.reobserve_run import reobserve
from firstpr.ingestion.run import check_discovery, crawl

DISCOVER_DAYS = 3
DISCOVER_CAP = 500
PER_SLICE = 50


def stamp(msg: str) -> None:
    print(f"[{datetime.now(timezone.utc).isoformat(timespec='seconds')}] {msg}", flush=True)


def main() -> None:
    stamp("daily start")
    n = reobserve()
    stamp(f"re-observed {n}")
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=DISCOVER_DAYS)
    window = count_issues(f"{BASE_Q} created:{_fmt(start)}..{_fmt(end)}")
    m = crawl(BASE_Q, start, end, max_issues=DISCOVER_CAP,
              per_slice=PER_SLICE, newest_first=True)
    stamp(f"discovered {m} (window has {window})")
    check_discovery(window, m)
    stamp("daily done")


if __name__ == "__main__":
    main()