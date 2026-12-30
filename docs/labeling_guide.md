# Labeling guide

Last updated: 2026-12-30 (mid-M3). If your committed `docs/labeling_guide.md` differs, keep the rules below as the reference.

Principle: **labels come only from events after the anchor; features come only from data up to the anchor.** A label rule must never use a feature we feed the model.

## 1. Ghost label (availability)

**Anchor t** = a snapshot where the issue passes the hard rules as known at t (OPEN, repo not archived, not locked, no open linked PR in that snapshot). Unknown (`NULL`) passes.
**Horizon W** = 30 days. W is a parameter. Report the label rate at 7, 14 and 30 days.

```
ghost = 1 if, within (t, t+W]:
  (a) any PR is linked to or opened for the issue (open or merged), or
  (b) the issue is closed without a merged PR.
ghost = 0 if the issue is still open with no linked PR at t+W (a "zombie" counts as 0).
  A close after t+W also proves it was open at t+W.
No label (censored) if t+W has not been observed yet.
```

Notes:
- Any close is a ghost: closed by a merged PR falls under (a), closed without a merged PR falls under (b). `state = CLOSED` is enough for the label.
- `state_reason` (`COMPLETED`, `NOT_PLANNED`, ...) is stored for analysis of ghost types. It is not a label input.
- A PR counts as "after t" if `issue_pull_requests.created_at > t`. A PR with `created_at <= t` and `closed_at <= t` is a pre-t abandoned PR and feeds the feature `closed_unmerged_pr_count`, not the label.
- Gap (unverified): a PR created before t but linked to the issue after t. `first_seen_at > t` is only an upper bound. The exact link time needs timeline events.
- `closedByPullRequestsReferences` is capped at 5 PRs. One PR already decides `ghost = 1`, so the cap affects count features only.

## 2. Anchors, maturity and splits

- Multiple anchors per issue are allowed, at most one per UTC day.
- **One anchor per issue per UTC day, the earliest `OPEN` snapshot of that day** (view `anchors`). Many same-day snapshots exist (repeated runs). We do not delete them. Earliest vs latest mattering in practice is unverified.
- **Maturity rule:** an anchor gets a label only when `t + W <= latest observation time`, even if its event was seen earlier. Otherwise early positives (knowable early) are labeled while negatives (known only at t+W) are skipped, which biases the label rate upward.
- **Run a full re-observation after t+W before reading label rates (B27).** Maturity is global, but `ghost = 0` needs a later snapshot of that same issue.
- An abandoned PR (closed unmerged) inside W still makes `ghost = 1` for that anchor. A later anchor after the PR closed is a separate row, and `closed_unmerged_pr_count` is a feature there.
- Splits are by time **and** an issue never spans train and test (function `split_rows`). Train: `t + W <= cut`. Test: `cut <= t < test_end`. An issue eligible for both stays in train. Per-repo cap: 3 issues per repo per side, ordered by a salted `md5` of the issue id.
- Earliest anchor is 2026-12-16 (verified), so the first matured 30-day labels appear around 2027-01-15. Anchors per day are uneven (114 on 12-16, 3,873 on 12-24, none on 12-19 and 12-22).

## 3. Vanished and PR-less closes

- Vanished issues (NOT_FOUND on re-observation) are **counted, not labeled**, until we know whether they were deleted or transferred (unverified).
- Closed issues with `merged_pr_count = 0` (`COMPLETED` or `NOT_PLANNED`) are still `ghost = 1` by rule (b).
- Observed so far (not labels yet, they have not matured): 23 closed issues = 16 closed with a merged PR, 5 `COMPLETED` with no merged PR, 2 `NOT_PLANNED`.

## 4. Responsiveness label (draft, not agreed)

- Learns from **PR outcomes only**: merged or not, time to first maintainer response.
- A zombie issue (open, no PR) has no PR outcome, so it is **unlabeled** for this model, not negative.
- Source: GH Archive PR events (native, no state reconstruction needed). Decision: hybrid (see `decisions.md`).

## 5. Hand-labeled sanity set (done, W = 7 days)

- 50 issues, 25 per automatic class, max 2 per repo per class. One labeler. Files in `eval/sanity/`.
- `claimed_at_t` uses only events up to t: `yes` = a maintainer had given it to someone, or an open PR existed; `unsure` = a claim with no maintainer reply or PR; `no` = neither.
- `hand_label` uses events in (t, t+7d]: `not_available` = closed, a PR appeared (even if only mentioned), or a maintainer gave it to someone who still held it; `unsure` = a claim or "started" still unanswered, with no PR; `available` = none of these.
- Compare times in UTC. GitHub shows local time (IST is UTC+5:30).
- Blind agreement: 47/49, 1 unsure (`ghost=1` 23/25, `ghost=0` 24/24).
- After review: both disagreements were time zone errors by the labeler (49/49). CSV left as labeled.
- Weighted by class (36 ones, 949 zeros): about 99.7% blind. The sample is small.
- 7 of 24 `ghost=0` rows labeled available already looked claimed at t. 3 were owner self-assignments; 4 had PRs that are not in `issue_pull_requests`.
- 2 of those 4 also had no assignee, so our data showed no claim.
- Cause (checked by hand, 4 cases): none was linked in the PR's Development section. 3 only mention the issue; 1 used `Closes #21 #23 #27 #29`, which linked only #21.
- Effect: such PRs are invisible to labels, the open-PR rule and PR features, so some `ghost = 0` may be wrong. How often is unmeasured.
- Says nothing about W = 30. Re-check these anchors after they mature.

## 6. Known label noise and unverified points

- `assignees = 0` does not mean available; `/claim` comments do not mean claimed (see `decisions.md` section 4).
- Some automated activity looks human and bumps `updatedAt`, so recency features must be human-only.
- `closedByPullRequestsReferences` does not see every PR (section 5). Sidebar links are not tested.
- Closed-then-reopened issues are not re-watched (unverified how common).
- `locked` and `is_archived` are stored per snapshot from 2026-12-26. Older anchors have `NULL` and are not filtered on them.
- Snapshots from before M3 lack `merged_pr_count`, and `linked_pr_count` may differ (B4, unverified). `open_pr_count` is computed the same way throughout; closed PRs filling the `first: 5` slots could hide an open one. Use `issue_pull_requests` for PR features.
- Early closes are concentrated in a few event repos (Aframp, Soroban-Cookbook, ...), so early positives may over-represent event behavior.

## 7. Implementation in SQL (M3, `schema.sql`)

- View `anchors`: the earliest `state = 'OPEN'` snapshot per issue per UTC day, kept only if `open_pr_count` is 0 or `NULL` and `locked` and `is_archived` are not true. Columns `issue_id`, `t`, `anchor_day`.
- Function `anchor_labels(w INTERVAL)` returns `(issue_id, t, ghost)` for anchors with `t + w <= max(observed_at)`:
  1. `ghost = 1` if a PR in `issue_pull_requests` has `created_at` in `(t, t+w]`.
  2. `ghost = 1` if `issues.closed_at` is in `(t, t+w]` (`closed_at`, not snapshot times, because closed issues stop being observed).
  3. `ghost = 0` if `issues.closed_at > t + w`, or the issue has an `OPEN` snapshot with `observed_at >= t + w`.
  4. Otherwise `NULL`: the issue vanished or was never seen again, so it is not labeled.
- Sanity check on 2026-12-26 with rules applied: 7d = 1,092 mature, 1,089 labeled, rate 0.041. Not a result.
- Function `split_rows(w, p_cut, p_test_end, p_cap)` returns `(issue_id, t, split, ghost)`. First 7d dry run: cut 2026-12-25, test end 2026-12-28; train 875 anchors (36 positives), test 5,048 anchors, labels due from 2027-01-03 17:15 IST.
- Tests: `tests/sql/test_anchor_labels.sql`, `tests/sql/test_anchors.sql` and `tests/sql/test_split_rows.sql`, run by hand.
- Report the label rate at 7, 14 and 30 days only on the **same** anchors once they all mature; a 7d rate on early anchors is not a 30d estimate, because a longer window only adds events but the early subset is different.
