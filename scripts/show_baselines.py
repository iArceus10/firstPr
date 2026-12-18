from firstpr.filtering.load import load_issues
from firstpr.filtering.rules import reject_reason
from firstpr.models.baselines import random_pick, newest, fewest_claims

rows = [r for r in load_issues() if reject_reason(r) is None]
print("candidates:", len(rows))
for name, fn in [("random", random_pick), ("newest", newest), ("fewest_claims", fewest_claims)]:
    print(name, [r["id"] for r in fn(rows)])