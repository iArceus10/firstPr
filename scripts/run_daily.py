from datetime import datetime, timedelta, timezone

from firstpr.ingestion.reobserve_run import reobserve
from firstpr.ingestion.run import crawl

BASE_Q='label:"good first iissue" is:issue state:open'
DISCOVER_DAYS=3
DISCOVER_CAP = 500

def stamp(msg: str) -> None:
    print(f"[{datetime.now(timezone.utc).isoformat(timespec='seconds')}] {msg}", flush=True)

def main() -> None:
    stamp("daily start")
    n=reobserve()
    stamp(f"re-observed {n}")
    end=datetime.now(timezone.utc)
    start= end-timedelta(days=DISCOVER_DAYS)
    m=crawl(BASE_Q,start,end,max_issues=DISCOVER_CAP)
    stamp(f"discovered {m}")
    stamp("daily done")

if __name__ == "__main__":
    main()