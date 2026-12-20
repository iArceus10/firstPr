from firstpr.db.session import get_conn
from firstpr.ingestion.reobserve import BY_IDS, fetch_by_ids

print(BY_IDS[:120])
print("...")
print(BY_IDS[-200:])

with get_conn() as conn:
    ids = [r[0] for r in conn.execute("SELECT node_id FROM issues LIMIT 3")]

for n in fetch_by_ids(ids):
    print(n["repository"]["nameWithOwner"], n["number"], n["state"], n["stateReason"])