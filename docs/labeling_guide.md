# Labeling guide

Last updated: 2026-12-21 (mid-M3). Reconstructed from the agreed decisions in the M3 chat. If your committed `docs/labeling_guide.md` differs, merge by hand and keep the rules below as the reference.

Principle: **labels come only from events after the anchor; features come only from data up to the anchor.** A label rule must never use a feature we feed the model.

## 1. Ghost label (availability)

**Anchor t** = a snapshot where the issue passes the hard rules (OPEN, repo not archived, not locked, no open linked PR in the latest snapshot).
**Horizon W** = 30 days. W is a parameter. Report the label rate at 7, 14 and 30 days.

```
ghost = 1 if, within (t, t+W]:
  (a) any PR is linked to or opened for the issue (open or merged), or
  (b) the issue is closed without a merged PR.
ghost = 0 if the issue is still open with no linked PR at t+W (a "zombie" counts as 0).
No label (censored) if t+W has not been observed yet.
```

Notes:
- Any close is a ghost: closed by a merged PR falls under (a), closed without a merged PR falls under (b). `state = CLOSED` is enough for the label.
- `state_reason` (`COMPLETED`, `NOT_PLANNED`, ...) is stored for analysis of ghost types. It is not a label input.
- A PR counts as "after t" if `issue_pull_requests.created_at > t`. A PR with `created_at <= t` and `closed_at <= t` is a pre-t abandoned PR and feeds the feature `closed_unmerged_pr_count`, not the label.
- Gap (unverified): a PR created before t but linked to the issue after t. `first_seen_at > t` is only an upper bound. The exact link time needs timeline events.
- `closedByPullRequestsReferences` is capped at 5 PRs. One PR already decides `ghost = 1`, so the cap affects count features only.

## 2. Anchors, maturity and splits

- Multiple anchors per issue are allowed (each snapshot that passes the hard rules).
- **One anchor per issue per day.** Many same-day snapshots exist (repeated runs). We do not delete them; the anchor builder takes one per issue per day.
- **Maturity rule:** an anchor gets a label only when `t + W <= latest observation time`, even if its event was seen earlier. Otherwise early positives (knowable early) are labeled while negatives (known only at t+W) are skipped, which biases the label rate upward.
- An abandoned PR (closed unmerged) inside W still makes `ghost = 1` for that anchor. A later anchor after the PR closed is a separate row, and `closed_unmerged_pr_count` is a feature there.
- Splits are by time **and** an issue never spans train and test. Per-repo cap (planned: 3 issues per repo) is applied at training-set build time in SQL.
- Earliest anchors are from about 2026-12-16 (unverified), so the first matured 30-day labels appear around mid-January 2027.

## 3. Vanished and PR-less closes

- Vanished issues (NOT_FOUND on re-observation) are **counted, not labeled**, until we know whether they were deleted or transferred (unverified).
- Closed issues with `merged_pr_count = 0` (`COMPLETED` or `NOT_PLANNED`) are still `ghost = 1` by rule (b).
- Observed so far (not labels yet, they have not matured): 23 closed issues = 16 closed with a merged PR, 5 `COMPLETED` with no merged PR, 2 `NOT_PLANNED`.

## 4. Responsiveness label (draft, not agreed)

- Learns from **PR outcomes only**: merged or not, time to first maintainer response.
- A zombie issue (open, no PR) has no PR outcome, so it is **unlabeled** for this model, not negative.
- Source: GH Archive PR events (native, no state reconstruction needed). Decision: hybrid (see `decisions.md`).

## 5. Hand-labeled sanity set (to do)

- About 50 issues, labeled by hand as available / not available / unsure.
- Label from outcomes and visible evidence only (assignment messages, linked PRs, maintainer replies), never from model features.
- Write the exact rule used for each "unsure" and report agreement with the automatic label honestly.

## 6. Known label noise and unverified points

- `assignees = 0` does not mean available; `/claim` comments do not mean claimed (see `decisions.md` section 4).
- Some automated activity looks human and bumps `updatedAt`, so recency features must be human-only.
- Whether open-only discovery plus re-observation sees every preempting PR depends on `closedByPullRequestsReferences` coverage (closing keywords vs sidebar links). Unverified.
- Closed-then-reopened issues are not re-watched (unverified how common).
