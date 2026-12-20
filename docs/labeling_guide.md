# Labeling guide

## 1. Ghost label (availability)
Anchor t = a snapshot where the issue passes the hard rules (OPEN, not archived, not locked, no open linked PR).
Horizon W = 30 days (parameter; report 7/14/30).
ghost = 1 if, within (t, t+W]:
  (a) any PR is linked to or opened for the issue (open or merged), or
  (b) the issue is closed without a merged PR.
ghost = 0 if the issue is still open with no linked PR at t+W (zombie counts as 0).
No label (censored) if t+W has not been observed yet.
Features use only data <= t. Labels use only events > t.


Multiple anchors per issue are allowed (each snapshot that passes the hard rules).
An abandoned PR (closed unmerged) inside W still makes ghost = 1 for that anchor.
A later anchor after the PR closed is a separate row; closed_unmerged_pr_count is a feature there.
Splits are by time AND an issue never spans train/test.