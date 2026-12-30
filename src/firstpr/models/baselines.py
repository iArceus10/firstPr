import random
import hashlib


def random_pick(rows, k=3, seed=0):
    return random.Random(seed).sample(rows, min(k, len(rows)))


def newest(rows, k=3):
    return sorted(rows, key=lambda r: r["created_at"], reverse=True)[:k]


def _tie_break(row):
    return hashlib.md5(f"{row['id']}fewest-v1".encode()).hexdigest()


def fewest_claims(rows, k=3):
    return sorted(rows, key=lambda r: (r["assignee_count"], r["comment_count"], _tie_break(r)))[:k]