from collections import Counter
from firstpr.filtering.load import load_issues
from firstpr.filtering.rules import reject_reason

rows = load_issues() #a list of dict
reasons = Counter(reject_reason(r) or "PASS" for r in rows)
print("total:", len(rows))
for reason, n in reasons.most_common():
    print(f"{reason:15} {n}")