# FirstPR: project state

> Read this first, then `docs/decisions.md` (the "why"), then `docs/labeling_guide.md` (label rules), then `src/firstpr/db/schema.sql`.
> Last updated: 2026-12-30, mid-M3 (branch `m3-labels`, not merged, not tagged). Last code commit: `7e9ae60` (daily.bat fix), after `e6d6c10` (B11).
> **Start the next chat with "Still to do" step 4 (score the baselines on the split).** Steps 1 to 3 are done. **A dated task is due: see "Jan 3 re-observation" below.**
> The last section, "Open questions / notes", is the owner's personal notes: read it, never edit it.

## Goal
Rank open GitHub issues by P(this person gets a merged PR), deliver the top 3, then help finish the PR.

**Core equation:** P(merged) = P(available) × P(maintainers respond and merge) × P(this person can solve it)

| Factor | Component |
|---|---|
| Available? | Ghost classifier (LightGBM) |
| Merged? | Repo responsiveness model (LightGBM) |
| Solvable? | Difficulty model + two-tower (stretch) |

Funnel: crawl → hard rules → features → ML scoring → rank → LLM explains top 3 → web app / Telegram. RAG (repo brief) happens only *after* the user picks an issue. Agent loop is v2.

## Stack
Python 3.11, Postgres 16 (Docker, **host port 5433**), httpx, psycopg3, pytest, LightGBM, PyTorch (stretch), sentence-transformers, Qdrant, FastAPI, Next.js, LLM behind a provider interface (Claude / Gemini / Ollama). Claude API is not free, so the LLM layer stays swappable.

## Environment (affects every command we give)
- Windows laptop, project at `D:\projects\firstpr`, timezone IST (UTC+5:30), venv at `.venv`.
- Git Bash: git, python, pytest, docker compose.
- **cmd or PowerShell (not Git Bash):** `schtasks`, `Set-ScheduledTask`, `scripts\daily.bat`. Git Bash rewrites `/SC`-style arguments.
- Docker Desktop must be running for the DB and for the daily job.
- GitHub token budget: 5,000 GraphQL points per hour.
- Repo: https://github.com/iArceus10/firstPr (`m3-labels` pushed after `7e9ae60`; push output not shown, unverified). Push before a new chat so Claude can read the latest code.

## Milestones
- [x] M0 hello GitHub (`m0-done`)
- [x] M1 crawler + schema (`m1-done`)
- [x] M2 rules + baselines (`m2-done`)
- [ ] **M3 labels + features** (in progress, branch `m3-labels`; see "M3 progress and plan")
- [ ] M4 ghost classifier
- [ ] M5 ranker (and responsiveness model from GH Archive PR events)
- [ ] M6 API + web app + LLM top-3
- [ ] M7a RAG V0-V2 (basic, hybrid, reranker)
- [ ] M7b RAG V3-V6 (threshold, strict prompt, fallback routing, verifier)
- [ ] M8 pipeline board + Telegram
- [ ] M9 eval, polish, demo

## Jan 3 re-observation (dated task)

**What:** one **full** re-observation on or after **2027-01-03 17:15 IST** (11:45 UTC). The newest test anchor is 2026-12-27 11:43 UTC, so its 7d window closes then.
**Why:** a `ghost = 0` needs an `OPEN` snapshot of that issue at or after t+7d (B27). Without it, test labels are mostly positives and the rate is badly inflated.

In Git Bash, with Docker Desktop running and the window left open until `done:`:
```bash
docker compose up -d
python scripts/run_reobserve.py
docker compose exec -T db psql -U firstpr -d firstpr < scripts/check_split_rows.sql
docker compose exec -T db psql -U firstpr -d firstpr < scripts/check_split.sql
```
- The 20:00 daily job on Jan 3 or later also does this, if it reaches `daily done` (check `logs/daily.log`).
- Running later is fine. Running earlier leaves part of the test set immature.
- **Check:** test `labeled` is close to 5,048, and `issues_in_both` is 0. Unlabeled rows are expected for vanished issues (unverified how many).
- Then record the test positives and rate here, and only then score the baselines.

## Current state

### Time split (M3 chat 7, 2026-12-30)
`split_rows('7 days', '2026-12-25 00:00+00', '2026-12-28 00:00+00')`, cap 3:

| split | anchors | issues | labeled | positives |
|---|---|---|---|---|
| train | 875 | 805 | 872 | 36 (4.1%) |
| test | 5,048 | 2,074 | 0 (immature) | - |

`issues_in_both` = 0. Train comes from 12-16 and 12-17 only (1,084 anchors before the split and cap).

7d labels by day after a full run at 11:36 UTC on 12-30 (all anchors, before the split):

| day | labeled | positives | rate |
|---|---|---|---|
| 12-16 to 12-18 | 1,089 | 45 | 4.1% |
| 12-20 | 496 | 9 | 1.8% |
| 12-21 | 1,357 | 180 | 13.3% |
| 12-23 | 2,123 | 370 | 17.4% |

Rates vary a lot by day, so train may not resemble test.

### Latest runs (2026-12-30)
- Manual `run_reobserve.py`: 4,686 ids requested, 72 NOT_FOUND.
- Scheduled run at 12:06 UTC reached `daily done`: 4,126 ids requested, 72 NOT_FOUND, discovered 500 (window 15,090), reaching back only to 12-29 15:56 UTC.

### Feature checks (M3 chat 5, `anchor_features`, 19,217 rows)
- `days_since_human_comment` non-null on 3,247. Anchors with `comment_count > 0`: 3,317, none without a stored comment, 41 stored one more than 1 hour after t.
- Comments by `author_type`: 3,447 `User`, 456 `Bot`.
- `issues.author_association`: `OWNER` 3,271, `CONTRIBUTOR` 1,020, `MEMBER` 593, `COLLABORATOR` 552, `NONE` 198, no `NULL`.
- Body: 5,322 anchors with checkboxes, 11,802 with file paths, longest body 39,426 characters. **15,344 anchors (80%) read text stored after t.**
- `stars` non-null on 3,873. `min(days_since_push)` = -0.0035 days (about 5 minutes, a push during the run).

### Data (Postgres), latest checks on 2026-12-27
- `issues` 5,634, all with text; `issue_texts` 5,658 rows (24 newer title or body versions).
- `anchors` = `anchor_features` = 19,217; 425 anchors have `closed_unmerged_pr_count > 0`.
- Re-observation: 4,134 open ids requested, 42 NOT_FOUND. Daily run at 11:44 UTC discovered 500 (window 9,253).
- Counts below are from 2026-12-26 or earlier.
- Re-observation run: 4,227 open ids requested, 36 NOT_FOUND, 4,191 snapshots written, all with flags (42 locked, 40 archived).
- `anchors`: 18,061 before the hard rules, 15,344 after.
- 7d labels after the rules: 1,092 mature, 1,089 labeled, rate 0.041 (before the rules: 1,275 / 1,272 / 0.048). Sanity check only.

Older counts (2026-12-24/25):
- **Re-measure before trusting any number below** with the SQL block in "Everyday commands".
- `issues`: about 3,175 at the last count (2,925 `OPEN`, 250 `CLOSED` = 240 `COMPLETED` + 10 `NOT_PLANNED`), more after later daily runs. 3 old issues no longer resolve (NOT_FOUND).
- `issue_snapshots`: 21,104 at the last count. Snapshots from before M3 have `NULL` in `merged_pr_count` and `state_reason`.
- `anchors` view: 9,381 rows (about 2.25 snapshots per anchor, so B5 was real). Anchors per UTC day: 12-16: 114, 12-17: 1,148, 12-18: 13, 12-20: 561, 12-21: 1,636, 12-23: 2,529, 12-24: 3,873. **12-19 and 12-22 have no anchors** (no run those days; 12-22 had no log block; laptop off is the likely cause, unverified).
- Earliest anchor is **2026-12-16 (verified)**, so the first 30-day labels mature around **2027-01-15**, and only once a later observation exists.
- First label dry run (old logic, no hard rules): 7d = 214 mature, 213 labeled, rate 0.089. Not comparable with the numbers above.
- Closes are concentrated in event-style repos (kellymusk/Aframp 23, Soroban-Cookbook repos 16 and 15, MhDTam/sonic-3d-viewer 11, mirabase/mirabase 9), consistent with bulk closes. Whether the 240 `COMPLETED` had a merged PR is not split yet.
- Discovery window sizes (good-first-issue, open, last 3 days): 8,555 on 12-23 and 10,006 on 12-24. We hold a tiny slice.
- `issue_pull_requests`: 25 rows at the first check (14 OPEN, 10 CLOSED unmerged, 1 MERGED), more since.

### Tables and views
`repos`, `issues`, `comments`, `issue_snapshots` (with `merged_pr_count`, `state_reason`, `locked`, `is_archived`, `stargazer_count`, `pushed_at`), `issue_pull_requests`, `issue_texts`, views `anchors` and `anchor_features`, functions `anchor_labels(w INTERVAL)`, `split_rows(w, cut, test_end, cap)` and `record_issue_text(...)`. See `src/firstpr/db/schema.sql`.

### Code that works
- `ingestion/github_client.py`: GraphQL client, retries with backoff, sleeps when rate limit is low, `GitHubError(errors)`, opt-in `allow_not_found` for partial results.
- `ingestion/crawler.py`: shared `BASE_Q`, search query (`includeClosedPrs: true`, PR ids and timestamps, `stateReason`), pagination, `window_query(base_q, start, end)` (public, single source of the query string), `slice_queries(..., newest_first=False)` date-slicing past the 1000 cap, `count_issues`.
- `ingestion/store.py`: upserts repos, issues, last 10 comments, PR rows, a snapshot per issue (now with stars and `pushed_at`), and calls `record_issue_text`.
- `ingestion/run.py`: `crawl(base_q, start, end, max_issues, per_slice, newest_first)` (commits per page, `seen` counts stored non-null nodes only), `check_discovery(window_count, discovered)` raises on a silent zero.
- `ingestion/reobserve.py`: by-id query (`nodes(ids:)`), field list sliced out of `SEARCH` (guarded by a test).
- `ingestion/reobserve_run.py`: re-observes all `OPEN` issues in batches of 50, counts not-found ids.
- `filtering/rules.py` + `load.py`: hard rejects on the latest snapshot. The per-anchor version of the same rules lives in the `anchors` view; keep the two in step.
- `models/baselines.py`: `random_pick`, `newest`, `fewest_claims` (ties broken by a salted md5 of the issue id).
- `scripts/run_daily.py` + `scripts/daily.bat`: daily job (re-observe, then discover last 3 days, newest slice first, 50 per slice, cap 500, loud failure on silent zero).
- `docker-compose.yml`: Postgres 16 on host port 5433 with a `pg_isready` healthcheck.
- SQL: view `anchors`, function `anchor_labels(w)` (maturity rule built in), view `anchor_features` (`age_days`, `comment_count`, `assignee_count`, `closed_unmerged_pr_count`, `days_since_human_comment`, `author_association`, `body_length`, `checkbox_count`, `file_path_count`, `primary_language`, `stars`, `days_since_push`), function `record_issue_text` (new row only when title or body changes).
- Tests: 25 pytest tests pass. SQL tests in `tests/sql/` (`test_anchor_labels`, `test_anchors`, `test_issue_texts`, `test_anchor_features`, `test_split_rows`) are **not** run by pytest; run them by hand after any `schema.sql` change.

### Repo layout (actual)
```
firstpr/
  PROJECT.md  README.md  docker-compose.yml  pyproject.toml  .env  .env.example  .gitignore  (logs/ ignored)
  docs/decisions.md  docs/labeling_guide.md
  scripts/   run_crawl.py apply_rules.py show_baselines.py run_reobserve.py run_daily.py daily.bat sample_sanity.sql check_split.sql check_split_rows.sql
             check_query.py check_reobserve.py check_discover.py probe_closing_prs.py + older exploration scripts
  eval/sanity/   sample.csv (hand labels) key.csv (automatic labels at sampling time)
  src/firstpr/
    db/          schema.sql session.py
    ingestion/   github_client.py crawler.py store.py run.py reobserve.py reobserve_run.py
    filtering/   rules.py load.py
    models/      baselines.py
  tests/unit/    test_rules.py test_store.py test_reobserve.py test_github_client.py test_crawler.py test_run.py test_baselines.py
  tests/sql/     test_anchor_labels.sql test_anchors.sql test_issue_texts.sql test_anchor_features.sql test_split_rows.sql
```

### Daily job (how it works)
1. Task Scheduler task `firstpr_daily` has two triggers: daily 20:00 and at logon (delay `PT5M`). Settings: `StartWhenAvailable` true, `MultipleInstances` IgnoreNew, battery restrictions off (all verified). A missed day only means fewer anchors.
2. `scripts\daily.bat` waits for the Docker engine (`docker info`, 30 tries, `ping` pause of 10 s, logs and exits if still down), then `docker compose up -d --wait` (waits for the healthcheck), then runs `scripts\run_daily.py`, appending everything to `logs\daily.log`. The retry loop itself has not been seen retrying (unverified).
3. `run_daily.py` re-observes every `OPEN` issue by id (snapshot, PR rows, catches closes), then discovers issues created in the last 3 days: slices newest first, 50 per slice, cap 500, and fails loudly if the window count is above 0 but nothing was discovered.
4. `Last Result: 267009` in `schtasks` means "currently running", not an error.
5. Verified end to end: a run started by `StartWhenAvailable` at 12:41 (24 Dec) finished with `discovered 500 (window has 10006)` and `Last Result: 0`.

## Everyday commands
```bash
docker compose up -d                                          # start Postgres
docker compose exec db psql -U firstpr -d firstpr -c "SQL"    # query the DB
docker compose exec -T db psql -U firstpr -d firstpr < src/firstpr/db/schema.sql   # apply schema (safe to rerun)
python scripts/run_crawl.py       # crawl more (edit dates/caps in the script)
python scripts/run_reobserve.py   # re-observe all open issues by id
python scripts/run_daily.py       # what the scheduler runs
python scripts/apply_rules.py     # rejection counts
pytest -q                         # 25 tests
docker compose exec -T db psql -q -v ON_ERROR_STOP=1 -U firstpr -d firstpr < tests/sql/test_anchor_labels.sql
docker compose exec -T db psql -q -v ON_ERROR_STOP=1 -U firstpr -d firstpr < tests/sql/test_anchors.sql
docker compose exec -T db psql -q -v ON_ERROR_STOP=1 -U firstpr -d firstpr < tests/sql/test_issue_texts.sql
docker compose exec -T db psql -q -v ON_ERROR_STOP=1 -U firstpr -d firstpr < tests/sql/test_anchor_features.sql
docker compose exec -T db psql -q -v ON_ERROR_STOP=1 -U firstpr -d firstpr < tests/sql/test_split_rows.sql
docker compose exec -T db psql -U firstpr -d firstpr < scripts/check_split.sql        # 7d maturity per day
docker compose exec -T db psql -U firstpr -d firstpr < scripts/check_split_rows.sql   # split counts
git --no-pager diff --staged      # avoids the less pager
```
Windows (cmd or PowerShell, not Git Bash):
```bat
scripts\daily.bat
type logs\daily.log
powershell -c "Get-Content logs\daily.log -Tail 15"
schtasks /Run /TN "firstpr_daily"
schtasks /Query /TN "firstpr_daily" /V /FO LIST
```
```powershell
(Get-ScheduledTask -TaskName "firstpr_daily").Triggers | Select-Object CimClass, Delay, StartBoundary
(Get-ScheduledTask -TaskName "firstpr_daily").Settings | Select-Object MultipleInstances, StartWhenAvailable, DisallowStartIfOnBatteries, StopIfGoingOnBatteries
```
Re-measure the data (run each with `docker compose exec db psql -U firstpr -d firstpr -c "..."`):
```sql
SELECT (SELECT count(*) FROM issues) issues, (SELECT count(*) FROM repos) repos,
       (SELECT count(*) FROM comments) comments, (SELECT count(*) FROM issue_snapshots) snapshots,
       (SELECT count(*) FROM issue_pull_requests) prs, (SELECT count(*) FROM anchors) anchors;
SELECT state, count(*) FROM issues GROUP BY 1;
SELECT min(observed_at), max(observed_at) FROM issue_snapshots;
SELECT state, merged, count(*) FROM issue_pull_requests GROUP BY 1,2;
SELECT anchor_day, count(*) FROM anchors GROUP BY 1 ORDER BY 1;
SELECT '7d' w, count(*) mature, count(ghost) labeled, round(avg(ghost),3) rate FROM anchor_labels('7 days')
UNION ALL SELECT '14d', count(*), count(ghost), round(avg(ghost),3) FROM anchor_labels('14 days')
UNION ALL SELECT '30d', count(*), count(ghost), round(avg(ghost),3) FROM anchor_labels('30 days');
```
Python scripts connect via `DATABASE_URL` in `.env` (port 5433).

## M3 progress and plan

### Done (all committed on `m3-labels`)
1. Ghost label defined (`docs/labeling_guide.md`): anchor t, horizon W = 30 days (a parameter), outcomes only, never features.
2. Per-PR table `issue_pull_requests` plus snapshot columns `merged_pr_count`, `state_reason`.
3. Crawl query widened (closed PRs, PR timestamps, `stateReason`), `store.py` writes the new rows.
4. Re-observation by id, with NOT_FOUND tolerance in `run_query`.
5. Daily job and Windows task. First real outcomes captured.
6. **B1 fixed:** newest-first slices plus per-slice cap (verified: 10 slices x 50 = exactly 500 of 8,555).
7. **B3, B8, B12 fixed:** shared `BASE_Q` and `window_query`, `check_discovery`, guard test for `BY_IDS`, `crawl` counts stored nodes only.
8. **B16 fixed:** Postgres healthcheck, `daily.bat` waits for the engine and fails loudly.
9. **B2 closed:** task fires by itself, plus logon trigger.
10. **B5 fixed:** `anchors` view, one per issue per UTC day.
11. `anchor_labels(w)` SQL function with the maturity rule.
12. **B18 fixed:** each snapshot stores `locked` and `is_archived` (`b9bd12e`).
13. **Label bug fixed:** a close after t+w now gives `ghost = 0` instead of NULL (`265a230`).
14. **Hard rules per anchor** in the `anchors` view (`dea7f62`).
15. **B20 fixed:** stars and `pushed_at` snapshotted (`c1b7740`), title and body versioned in `issue_texts` (`6cf3823`, `ddbc1d0`).
16. **`anchor_features` view**, first four features (`cd7b491`).

17. **Feature builder step 1 done (M3 chat 5):** human comment recency (`4cc0970`), `author_association` (`1b2c892`), body features (`be19e7e`), language, stars, push age (`be3c903`). `test_anchor_features.sql` has 7 checks, all `ok`.
18. **Sanity set done (M3 chat 6):** 50 issues at W = 7, blind agreement 47/49 with 1 unsure. Sample frozen by `scripts/sample_sanity.sql` (table `sanity_sample`), files in `eval/sanity/`. Found a PR coverage gap (B26). Details in `docs/labeling_guide.md` section 5.

19. **Time split done (M3 chat 7):** `split_rows` (`f18471d`), `scripts/check_split.sql` (`53e7ea0`), `tests/sql/test_split_rows.sql` with 5 checks, all `ok` (`de884be`).
20. **B11 fixed** (`e6d6c10`), `tests/unit/test_baselines.py` added.
21. `daily.bat` fix committed (`7e9ae60`): intended change is `python -u` so the log is written line by line (commit diff not shown, unverified).

### Still to do, in order
1. Feature builder: **done** (Done 17). `author_is_repo_owner` was skipped (see `decisions.md` section 6).
2. Hand-labeled sanity set: **done** (Done 18).
3. Time-based split: **done** (Done 19).
4. Score the three baselines on the split's **test** anchors (B11 is fixed). `scripts/show_baselines.py` still ranks today's issues, so it must read anchor rows and compare picks with `ghost`. **A good pick is `ghost = 0`.** Decide first how "top 3" is defined across anchors (for example per test day). Code can be written now; numbers wait for the Jan 3 re-observation. Report the label rate at W = 7, 14 and 30 as they mature.
5. Make `per_slice` adapt to the slice count (B19): `max(25, cap // slice_count)` after materializing `list(slice_queries(...))` (only count calls, nearly free).
6. Decide how the responsiveness label comes from GH Archive PR events (hybrid decision, see `decisions.md`). This can slip to M5.

**M3 exit test (proposed, not yet agreed):** anchors and labels build reproducibly from SQL, a time-split train/test set exists (done for 7d), all three baselines are scored against matured labels with the leakage rules from `decisions.md` section 6 respected. Merge to `main` and tag `m3-done` only then.

## Bugs and risks

I cannot guarantee there are no other bugs. **The P1 list is empty.** Each bug says how we found it.

### Closed in M3 chat 2
- **B1** daily discovery never reached the newest issues. Fixed with `newest_first` and `per_slice`. Verified on real data.
- **B2** scheduled run unconfirmed. Verified: the task fires by itself, `StartWhenAvailable` catches missed nights, logon trigger with `PT5M` added, `MultipleInstances` is IgnoreNew.
- **B3** typo in a query string failed silently. Fixed with shared `BASE_Q`, shared `window_query`, `check_discovery`.
- **B5** same-day duplicate snapshots. Fixed in the `anchors` view (earliest snapshot per issue per UTC day). Whether earliest vs latest matters is unverified.
- **B8** `ISSUE_FIELDS` sliced by string search. Guard test `test_by_ids_is_well_formed` added.
- **B12** `discovered` overcounting. `crawl` now counts stored non-null nodes only. The March 190 vs 189 gap is not re-checked (unverified).
- **B16** `Connection refused` at the 20:00 run (12-21). Cause was never confirmed (Docker not up, or Postgres not ready). Fixed by healthcheck plus `--wait` plus an engine wait loop. The retry loop has not been seen retrying (unverified).
- **B17** 113 closes in 10 minutes. Explained: bulk closes in a few event repos, not a bug.

### Closed in M3 chat 3
- **B18** `locked` and `is_archived` were not point-in-time. Fixed for new snapshots. Old rows are NULL and pass the rules.
- **Label gap** (no number): issues closed after t+w were NULL, not 0. Found by reading the SQL, confirmed on 4 real anchors, fixed.

### Closed in M3 chat 4
- **B20** feature sources not point-in-time. `author_association` was never overwritten (checked in `store.py` and git history). Stars and `pushed_at` are snapshotted, title and body versioned, `primary_language` leak accepted.

### P2: fix before or while building features and labels
- **B4. `linked_pr_count` changed meaning (unverified).** `open_pr_count` has been computed the same way (`state == "OPEN"`) since the first snapshot code (verified in git history). Old snapshots lack `merged_pr_count`. Since `includeClosedPrs`, closed PRs could fill the `first: 5` slots and hide an open one (not observed). Use `issue_pull_requests` for PR features.
- **B6. Vanished issues are re-requested every run.** NOT_FOUND grew from 3 to 36 (12-26), 42 (12-27), 72 (12-30). Deleted or transferred is unverified. Count them, do not label them; add a marker once decided.
- **B7. Reopened issues stop being watched (unverified).** `reobserve` selects `issues.state = 'OPEN'`.
- **B19. Discovery sampling is even per time slice, not per issue, and `PER_SLICE=50` / `DISCOVER_CAP=500` are hard-coded.** On 12-30 the cap hit after 10 slices, covering only back to 12-29 15:56 UTC of the 3-day window. Fix direction in "Still to do" step 5.

- **B22. Automation on `User` accounts counts as human** in `days_since_human_comment` (e.g. `tentoumushii`, `console-mojoadmin`). Size not measured.
- **B23. Body features use text stored after t on 80% of anchors.** How often that text differs from the text at t is unverified. In M4, compare with and without body features.
- **B24. `stars` and `days_since_push` are `NULL` for older anchors,** so missingness tracks time. With a time split, train and test may differ in it. Check in M4 (unverified).
- **B25. `file_path_count` also counts paths inside URLs** (from the regex, not measured).
- Break-it runs for the four new features (bot filter, `author_association`, text ordering, stars from `repos`) were not shown (unverified).
- **B26. PRs that are not linked as closing the issue are invisible** to labels, the open-PR rule and PR features. 4 of 24 sampled `ghost = 0` rows had such a PR (all made before t; 3 mention only, 1 `Closes #21 #23 #27 #29`, which linked only #21). Some `ghost = 0` may be wrong. Size over the whole data is unmeasured; timeline cross-reference events would be needed (unverified).

- **B27. Maturity is global, but proof of a negative is per issue.** `anchor_labels` calls an anchor mature from the newest snapshot in the whole table, yet `ghost = 0` needs a later `OPEN` snapshot of that issue. After partial runs, 12-21 showed 426 labeled of 1,366 at 37.6% positive; after a full run, 1,357 at 13.3%. **Run a full re-observation before reading any label rate.** No code fix yet.
- **B28. Daily runs that never finished.** Three starts in `logs/daily.log` (12-27 18:21, 18:22, 12-30 07:48 UTC) stop with `^C`; `Last Result: -1073741510` (ended by Ctrl+C or console close). The owner did not knowingly interrupt it. **Cause unverified.** A later scheduled run (12-30 12:06 UTC) reached `daily done`. `ExecutionTimeLimit` is 72 h, so it is not the cause. Watch the log.

### P3: cleanup
- **B9.** `scripts/test_store.py` (old exploration script) has the same basename as `tests/unit/test_store.py`. `testpaths` hides the clash. Rename the script.
- **B10.** `iter_issues` and `iter_pages` in `crawler.py` are near-duplicates.
- **B11. Fixed (M3 chat 7).** `fewest_claims` breaks ties by md5 of the issue id. Whether it still overlaps `newest` is not re-checked.
- **B13.** Secondary rate limits are not handled. Point cost of re-observation (now about 2,000 issues) and of 500-issue discovery was never measured. `_wait_if_low` only runs after a successful response.
- **B14.** One `MERGED` PR is linked to a still-open issue. Not examined. It could be a feature or a hard rule.
- **B15.** Data counts in this file are stale after any run. Re-measure with the SQL above.
- **B21.** `test_anchor_labels.sql` returns 0 rows, with no FAIL, on an empty database, because maturity uses the newest snapshot in the whole table. On the real DB expect 4 rows.

## Open questions (Q&A log and unresolved checks)

### A. Schema and data model (earlier chats)
- **Why not `full_name` as the primary key?** Repos get renamed or transferred, which would break every foreign key. We key on GitHub's numeric `databaseId`; `full_name` is a plain mutable column (not UNIQUE).
- **Which `repos` columns change over time?** `stargazer_count`, `pushed_at`, `is_archived`, `primary_language`, `full_name`. They are overwritten by upsert, and history lives in snapshots.
- **Two uniqueness rules for issues?** `id` (primary key) and `UNIQUE (repo_id, number)`, because numbers repeat across repos.
- **How does the DB stop an issue pointing at a missing repo?** A foreign key `repo_id REFERENCES repos(id)`. It forces insert order repos, issues, comments.
- **Should `author_login` allow NULL?** Yes, deleted accounts.
- **Labels as a `TEXT[]` list: what do we lose?** Colors, descriptions, and when a label was added.

### B. Ingestion (earlier chats)
- **Why a generator (`yield`) for pages?** A list holds everything in memory before any write. A generator lets us store each page as it arrives and stop early.
- **How do we get past the 1000-result search cap?** Split `created:START..END` until each slice's `issueCount` fits.
- **Where do we enforce "at most 3 issues per repo"?** At training-set build time in SQL, not in the crawler, because it is a modeling choice and raw data lets us change it without recrawling.
- **Why did Python hit the wrong database?** A local Windows Postgres owned port 5432; Docker Postgres is on 5433.
- **What did Ctrl+C mid-crawl show?** Commits per page work: 2 committed pages survived, the third was discarded.

### C. Filtering and baselines (earlier chats)
- **Three rules to throw an issue out for certain, and one tempting rule to avoid?** Reject: not `OPEN`, repo archived, locked, latest snapshot shows an open linked PR. Avoid: "`assignee_count = 0` means available" or "a `/claim` comment means taken".
- **Should a repo with 200 good-first-issue labels count like a repo with 2?** No. It suggests mass-labeling or automation, so use repo GFI count and its fraction as features and cap issues per repo.
- **Why does `open_pr` use the latest snapshot, not "ever seen"?** PRs close. Today both give 174 because all crawls were within days of each other.

### D. Label design (M3 chat 1)
- **What observable outcome defines a ghost without using any feature?** `ghost = 1` if, within (t, t+W], any PR is linked or opened for the issue (open or merged), or the issue closes without a merged PR. `ghost = 0` if it is still open with no linked PR at t+W. No label until t+W has been observed. W = 30 days, as a parameter.
- **Where does the zombie (still open, no PR) go?** Negative for ghost (still available). Unlabeled for the responsiveness model, which learns from PR outcomes only.
- **A PR is opened within W but abandoned by day 10: still a ghost?** Yes, for that anchor. A newcomer arriving on day 11 is a different anchor, and `closed_unmerged_pr_count` is a feature there.
- **Consequence for splits?** One issue can have many anchors, so splits are by time and an issue never spans train and test.
- **GH Archive backfill: pro and con?** Pro: labels immediately and at scale. Con: it stores events, not state, so assignee count, newest comments, bodies and labels at a past t must be replayed, with gaps and train/serve skew. **Decision: hybrid.** Live re-observation for the ghost model; GH Archive for the responsiveness model (PR events are native).
- **What to start today so labels exist by mid-January?** Daily snapshots of a large, age-diverse pool, plus re-observation by id so closes are seen.
- **Why can't same-day snapshots be independent training rows?** Near-identical features and the same future outcome would make evaluation look better than reality. One anchor per issue per day.
- **Why must early positives wait for t+W?** A positive is knowable early but a negative is only known at t+W. Labeling early positives and skipping immature negatives biases the label rate upward.
- **Is `stateReason` a label input?** No. Any close is a ghost already, so `state = CLOSED` is enough. We keep `state_reason` for analysis of ghost types.
- **Are vanished issues (NOT_FOUND) ghosts?** Probably, but unverified (a transfer keeps the work alive under a new id). Counted, not labeled.

### E. Pull-request data and re-observation (M3 chat 1)
- **Which fields must re-observation fetch?** `id` and `databaseId`, `state`, `stateReason`, `closedAt`, `comments.totalCount`, `assignees.totalCount`, labels, and per PR `id databaseId number state merged createdAt closedAt mergedAt author`. `observed_at` is our own timestamp.
- **How do we tell a new PR from one abandoned before t?** Store per-PR rows with `created_at` and `closed_at`. After t means `created_at > t`; `created_at <= t` and `closed_at <= t` is a pre-t abandoned PR. A PR created before t but linked after t is only bounded by `first_seen_at` (unverified gap).
- **Does `includeClosedPrs` change what we see?** The argument exists (no GraphQL error). The probe showed the default already returns merged PRs (10 of 10). Whether the argument alone is what exposes closed-unmerged PRs is unverified in isolation, but 10 CLOSED-unmerged PR rows have been captured since adding it.
- **Does the widened query change the `open_pr` hard rule?** No. The rule counts only `state = OPEN` PRs.
- **`first: 5` undercounts crowded issues. Does that hurt the label?** No: one PR already decides `ghost = 1`. It only blurs count features.
- **Why does `UPSERT_PR` never update `created_at`, `author_login`, `first_seen_at`?** They are facts that must not move, and `first_seen_at` is our "linked after t" bound.
- **Why does re-observation select only `OPEN` issues?** A closed issue's outcome is already recorded. Catch: a reopened issue is no longer watched (B7).
- **My prediction was wrong (3 issues came back `CLOSED`). A bug?** No. They closed after we crawled them, which is exactly what the search-only crawl cannot see.
- **Why did `closed_after_open` show 0, then 23?** The check script only printed; a snapshot exists only when `store_issue` runs. After the full run it showed 23.
- **How did the by-id run crash, and how is it fixed?** Missing ids return `null` plus a `NOT_FOUND` error, and `run_query` raised on any `errors`. Fix: `run_query(..., allow_not_found=True)` returns the partial data only when every error is NOT_FOUND; mixed errors still raise.
- **Why is `allow_not_found` off by default?** In a normal crawl a missing node would be a bug and should fail loudly.

### F. Testing, tooling and operations (M3 chat 1)
- **Why did the 11 earlier tests miss the lost `return` in `run_query`?** They patched around it. `test_github_client.py` is the first test that runs the real function, and it caught the bug on its first run. Lesson: every new code path needs a test that executes the real function.
- **Why did `pytest -q` fail on `test_store.py`?** Two files with the same basename (`scripts/` and `tests/unit/`). Fix: `testpaths = ["tests"]` (and rename the script, B9).
- **Why discover only the last 3 days?** Re-observation already refreshes known issues by id; re-searching all history costs many more points for the same rows. (But see B1.)
- **Will the task run by itself every day?** Yes at 20:00, if the laptop is on, you are logged in, and Docker Desktop is running. A missed run starts when the laptop is next available. Unconfirmed in practice (B2).

### G. Unresolved checklist (carried over, with status)
- [ ] Are `databaseId`s unique across all of GitHub (issues, comments)? Unverified.
- [ ] What exactly does `closedByPullRequestsReferences` cover? Partly answered (4 hand-checked cases): PRs that only mention an issue are not returned, and `Closes #a #b` linked only the first. Sidebar links not tested. Capped at 5.
- [ ] March crawl: 190 fetched, 189 stored. Unverified (maybe B12, not re-checked).
- [ ] Do all 14 archived-repo issues also appear locked? Check with SQL.
- [x] `author_type = Bot`. **Resolved:** 456 of 3,903 comments are `Bot` (the old 0-of-44 result came from a small sample). Automation on `User` accounts remains (B22).
- [ ] Is `CONTRIBUTOR` sometimes a hidden maintainer? Hypothesis only.
- [ ] `fewest_claims` tie-break (B11).
- [x] Is `issues.author_association` populated? **Yes,** no `NULL` in 5,634 issues.
- [ ] Secondary rate limits (B13).
- [ ] Per-page cost about 1 point from small samples. Re-measure, including re-observation.
- [x] Closed issues never appear in search data. **Resolved:** by-id re-observation captures them (250 so far).
- [ ] Vanished issues, deleted or transferred? (B6)
- [ ] Do reopened issues occur, and do we miss them? (B7)
- [ ] The MERGED PR on an open issue (B14).
- [x] Earliest anchor date. **Resolved:** 2026-12-16, first 30-day labels about 2027-01-15.
- [x] The unlabeled 7d anchors. **Resolved:** 7 rows at inspection; 4 were the label gap (fixed), 3 were `homayounmmdy/pure_brew` issues not seen since 12-17 (possibly NOT_FOUND, unverified).
- [ ] New: why 12-19 and 12-22 have no anchors (laptop off?). Check `logs/daily.log`.
- [ ] New: does earliest vs latest snapshot per day change anything in practice?
- [ ] New: does the `daily.bat` Docker wait loop retry correctly when Docker Desktop is still starting? Not seen retrying.
- [ ] New: split the 240 `COMPLETED` closes into with and without a merged PR.
- [x] Do old `open_pr_count` values mean the same? **Same computation** (git history). The `first: 5` risk stays under B4.

### H. M3 chat 2: discovery, scheduler, anchors, labels
- **If we only switch on newest-first and keep the 500 cap, what gets sampled?** Only the newest 500 of the newest slice, and the 3-day windows overlap, so mostly issues we already hold. Newest-first alone moves the bias. A per-slice cap is needed.
- **With `per_slice=50` and cap 500 on 11 slices, how many slices are touched?** 10, so only the oldest is skipped. The right rule is `per_slice ~ cap / slice_count` (B19).
- **Why was `discovered` exactly 500, not 500 to 524?** 50 is a multiple of the page size 25, so each slice stops after two pages. Overshoot only appears when `PER_SLICE` is not a multiple of 25.
- **Which function gives the window count for `check_discovery`, and with which string?** `count_issues(q)` with the same `window_query(BASE_Q, start, end)` the crawl uses.
- **Is importing the private `_fmt` into `run_daily.py` OK?** No. A leading underscore means module-private, and a second copy of the query string can drift (that is how the `"iissue"` typo happened). Fix: public `window_query`.
- **Does the data survive recreating the Postgres container?** Yes, the named volume `pgdata` holds it (verified: counts kept growing).
- **Why `docker compose up -d --wait` needs a healthcheck?** Without one there is nothing to wait for, so Python can connect before Postgres accepts connections.
- **Why add a logon trigger when `StartWhenAvailable` exists?** `StartWhenAvailable` fires whenever the scheduler decides (12:41 once), and only after a 20:00 slot was missed. A logon trigger is predictable: one run about 5 minutes after you log in. Overlap is ignored by `MultipleInstances IgnoreNew`.
- **Earliest or latest snapshot per day for the anchor?** Earliest: a later same-day snapshot may already reflect events after the first one. Unverified in practice.
- **Which "day"?** UTC date of `observed_at`, because IST would split one UTC day into two.
- **Do old snapshots with `NULL` `merged_pr_count` qualify as anchors?** Yes for the label side (it uses `issue_pull_requests` and later snapshots). They are limited as feature sources (B4).
- **Why is `open_pr` fine to apply per anchor but `locked` is not?** `open_pr_count` is stored in each snapshot (known as of t). `locked` and `is_archived` are overwritten on `issues` and `repos`, so applying them to old anchors leaks the present (B18).
- **Why is the 7-day label rate at most the 30-day rate on the same anchors, and why can't 7d estimate 30d?** A longer window only adds events. But the 7d set is an earlier, different subset of anchors, so the rates are not comparable until the same anchors mature at both horizons.
- **Why did 14d show 0 mature rows?** The earliest anchor is 12-16 and the latest observation is about 12-25, so 14 days have not passed yet for any anchor. (My own miss: I predicted only 30d would be 0.)

### I. M3 chat 3: hard rules per anchor
- **Why not reject old anchors using today's flags?** An issue locked after t was available at t; that would use the future to choose training rows.
- **Why no `DEFAULT FALSE` on the new columns?** It would claim old snapshots were observed as not locked. NULL means not recorded.
- **Why is a close after t+w a 0?** It proves the issue was open at t+w. PR and close-in-window branches come first, so they still win. Reopened issues could hide an earlier close (B7, unverified).
- **Why filter after picking the day's earliest snapshot?** The anchor stays the first observation of the day; if it fails the rules, the day is dropped.

### J. M3 chat 4: point-in-time features
- **Was `author_association` really a leak?** No. The upsert never updates it, so it is frozen at first sight.
- **Why not use today's `pushed_at` for old anchors?** A merge after t moves it, which leaks the outcome.
- **Why version text only on change?** Bodies are large and rarely differ between runs.
- **Why copy existing text from `issues` once?** Closed issues are never re-observed, so they would have none.
- **Why is `comment_count` read from the snapshot?** `issues` holds today's value, including comments made after t.
- **Why did `texts` not grow on the first real run?** No stored title or body had changed. The next daily run showed 24 new versions.

### K. M3 chat 5: features
- **What is a human comment?** Who produced it, not whether it is useful: `author_type` is not `Bot`. `/claim` and "I'll take this" count.
- **Why not filter repeated text?** The top repeated text is a claim (39 issues), so a threshold would drop real people.
- **Why `IS DISTINCT FROM 'Bot'`?** `<> 'Bot'` would silently drop rows with a `NULL` type.
- **Recency with no human comment?** `NULL`, because 0 would mean "just now".
- **Why not clamp `days_since_push` with `GREATEST(x, 0)`?** Postgres ignores `NULL` there, so "not recorded" would become 0.
- **Why fall back to the earliest text?** Otherwise old anchors would show an empty body.

### L. M3 chat 7: time split
- **Which horizon now?** 7d, as a dry run of the split logic. It says nothing about 30d.
- **Why a gap of W?** So every training label is known before the test period starts.
- **What does the gap mean for 30d?** Labels arrive mid-January 2027, but the first gapped 30d split is possible only around mid-February, with 12-16 as the only training day. Baselines do not train, so they can be scored before that.
- **An issue on both sides?** It stays in train and its test anchors are dropped. Dropping it from train would use the future to choose training rows.
- **How does the cap pick issues?** 3 issues per repo per side, ordered by `md5(issue_id || 'split-v1')`, using no outcome or feature.
- **Is a snapshot 9 days after t proof for a 7d negative?** Yes. PR creation dates show whether one appeared inside the window. Reopened issues are the exception (B7, unverified).
- **Break-it runs for `split_rows` and the B11 test were not shown** (unverified).

## Known data biases
- Stars and `pushed_at` are `NULL` in snapshots before they were first recorded (B20), so only 3,873 of 19,217 anchors have them.
- Anchors older than the first stored text version use that later copy (accepted leak: 80% of anchors exposed, share actually changed unverified).
- `primary_language` is today's value (accepted leak, unverified how often it changes).
- Each early crawl slice took the first 300 results in GitHub's default order, not a random sample.
- **Daily discovery now samples evenly per time slice, not per issue** (B19): newest slices first, 50 per slice, cap 500. Slices with fewer issues are sampled more densely.
- Event repos (e.g. `opencodeiiita/*`) with bursts of `/claim` comments are over-represented in early samples. Closes are also concentrated in a few event repos (Aframp, Soroban-Cookbook, ...), which makes the per-repo cap more important.
- The 7d split trains on two early days (36 positives after the cap) and tests on 12-25 to 12-27. Test holds only issues not used in training, so it leans to later discoveries.
- Sample is only "good first issue"-labeled issues, so the GFI-label baseline is degenerate (replaced by `fewest_claims`).
- Per-repo cap (planned: 3) is enforced at training-set build time, not crawl time.
- We hold a few thousand issues out of tens of thousands created in the last 60 days (69,247 at the 12-21 check).
- Re-observation only watches issues we already hold, so outcomes exist only for those.
- **Anchors are uneven across days** (114 on 12-16 up to 3,873 on 12-24, none on 12-19 and 12-22). The earliest, first-to-mature anchors are few (about 2% mature at 7d) and not representative.
- Many same-day snapshots; the `anchors` view takes one per issue per day, but raw snapshot counts overstate the data.
- Comment-derived features see only the newest 10 comments per issue.
- `locked` and `is_archived` are unknown (NULL) in snapshots before 2026-12-26, so old anchors are not filtered on them.
## Open questions / notes
1. So first to build and take decisions for a schema, first I created a file called explore_issue.py, so that I can understand how an issue might look like and what fields can be of interest to my ML. Heres the output:

$ python explore_issue.py 
opencodeiiita/save_it # 46 | assignees: 1
    CONTRIBUTOR | 2026-12-14T09:37:39Z | I CAN AND I WILL DO IT
    CONTRIBUTOR | 2026-12-14T09:39:52Z | /claim 
    COLLABORATOR | 2026-12-14T09:39:54Z | > I CAN AND I WILL DO IT  Hey @Aarav471471! Do you have Android Studio set up, a
    CONTRIBUTOR | 2026-12-14T09:40:08Z | I CAN AND I WILL DO IT
    CONTRIBUTOR | 2026-12-14T09:40:15Z | i am having the setup already
backstage/community-plugins # 7868 | assignees: 0
    CONTRIBUTOR | 2026-04-05T23:39:05Z | Hi, I would like to help with this! Which workspace would you recommend starting
    CONTRIBUTOR | 2026-04-07T14:37:21Z | Hi @rathi-yash, I would just grab from the top of the list to be honest 👍 
    CONTRIBUTOR | 2026-04-07T14:39:37Z | sure sounds good, will get started today itself!
    CONTRIBUTOR | 2026-04-19T16:59:43Z | @awanlin, @hopehadfield and I have started creating PRs, could you let us know w
    CONTRIBUTOR | 2026-04-21T14:37:02Z | @hopehadfield to check and update the list!
oppia/oppia # 20766 | assignees: 2
    NONE | 2024-12-18T21:31:50Z | This issue also applies to the insert mathematical formula function.
    NONE | 2024-12-18T21:31:50Z | This issue also applies to the insert mathematical formula function.
    NONE | 2026-02-14T23:55:08Z | I can't find the "Mixed Number" dropdown. Is it changed into a new name ?-  http
    NONE | 2026-02-15T00:37:13Z | The test server has different names for testing, so you can just select any of t
    MEMBER | 2026-06-25T17:03:11Z | ### Technical Breakdown: Images fail to show up after opening and closing a conc
opencodeiiita/TheLastHand # 42 | assignees: 1
    NONE | 2026-12-13T21:09:35Z | /cheesecake
    NONE | 2026-12-13T21:09:35Z | cheesecake 
    CONTRIBUTOR | 2026-12-13T21:13:37Z | /shazam
    CONTRIBUTOR | 2026-12-13T21:18:06Z | /info
    NONE | 2026-12-13T21:18:10Z | | User | Repo | Count | Timestamps | |------|------|-------|------------| | vais
opencodeiiita/GeekTalk # 25 | assignees: 1
    NONE | 2026-12-14T08:45:46Z | /claim
    CONTRIBUTOR | 2026-12-14T08:46:05Z | /claim 
    COLLABORATOR | 2026-12-14T08:51:31Z | Assigned to @prakhar81980 (first claim). Please also open your Issue #0 PR. You 
    CONTRIBUTOR | 2026-12-14T08:53:18Z | /claim
    NONE | 2026-12-14T09:40:40Z | /info

---
- Now we try to figure out which fields can help us know if the issue is already claimed, the nodes field - the state, locked, created and updated at(their comparison), assignees field, comments field, timelinesItems 
- Fields like state, locked, updated at assignee, comments timelineItems erc. can help know if maintainers respond to the newcomers
-cant see the authorassociation field for this issue, tho it can be used to classify ghost issues using signals like has_maintainer_comment and time_to_first_maintainer_reply, if feature builder sees a NONE claime followed by a member reply, it mmight be that the issue is claimed even tho assignee count is 0. if NONE comments but dissapears, so my classifer can prolly learn that an old outsider claim with no recent activity menas the issue is stuck in unclear progress, whereas if a contributer claimed it a day ago, I might want to skip it.
-we might encounter non zero fields which are zero for this one
---
Heres claudes response on what I missed:
-It was created today. createdAt is 2026-12-12, which is today's date. Brand-new issues have no history, so they look the same whether they're good or ghosts. A sample made of fresh issues is biased.
-The author is the repo owner. The issue author is pendulum-max and the repo is pendulum-max/Veritag. Someone labeling their own tiny repo's issues "good first issue" is a different situation from an established project triaging for newcomers. A feature like author_is_repo_owner may be useful.
-The repo has 14 stars. A tiny repo with a brand-new issue and no maintainer history means we know almost nothing about its responsiveness. This is the cold-start problem at the repo level.
-The body is rich. It lists file paths, acceptance criteria, and a test command. That is useful for the difficulty model (body length, number of files mentioned, number of checkboxes) and for RAG later (file paths are free retrieval hints).
A feature like "number of claim comments" would mislead the model here. The stronger signal is an assignment message or a non-zero assignee count. This is the kind of thing a classifier only learns if we give it the right features.
Some comments are noise and sample is biased cuz 3/5 issues are from same owner.
Sorting by updated-desc surfaces whatever is hot right now. A model trained on this would learn "event repo behavior," not general open source. Our crawler needs varied queries (different languages, sorts, age ranges) and ideally a per-repo cap.
Comments need their own rows, with author, association, timestamp, and the raw body.
You need a stable unique ID for issues and comments, so rerunning the crawler doesn't duplicate rows (the duplicated oppia comment is a warning). That's your answer to one of the two tricky questions, so find the field.
We need to know when we saw each thing, not just when it was created.



1. Why not use full_name as the primary key?
Repositories on GitHub get renamed or transferred to new organizations (e.g., user/tool → org/tool), which would break every foreign key link in issues and snapshots if full_name were the primary key. Instead, we use GitHub's immutable integer databaseId (or a surrogate id) as the primary key and keep full_name as an updatable UNIQUE column.

2. Which columns in repos will change over time?
stargazer_count, pushed_at, is_archived, primary_language, and full_name (upon rename/transfer) all change as the repository evolves, alongside our updated_at/crawled_at metadata. Only the primary ID (and repo created_at, if stored) remains permanent, so the crawler will overwrite those mutable columns via UPSERT while a separate snapshot table tracks historical trends later.

3.An issue has number 7 in one repo and number 7 in another. What combination of columns uniquely identifies an issue other than its id? (This becomes a second uniqueness rule.)
-> (repo_id, number) uniquely identifies an issue.

4. Every issue belongs to a repo. How should the database enforce that an issue can't point at a repo that doesn't exist? (Look up "foreign key" in the glossary.)
-> Add a FOREIGN KEY (repo_id) REFERENCES repos(id) constraint.

5. In our explored data, author can be missing (deleted accounts). Should author_login allow NULL?
-> Yes, allow NULL for deleted/ghost accounts.

6. Labels: one issue has several. Is a list of names in one column good enough for now? What would you lose?
-> Yes (TEXT[]); you lose label colors and descriptions.



- when remaining hits 0, the client should sleep until resetAt and then continue. It should not crash and should not keep hammering the API. Network blips and GitHub 502s should be retried with growing waits (1s, 2s, 4s...), which is called exponential backoff.

 Headers exist, so we don't need rateLimit { } in every query. x-ratelimit-reset is a Unix timestamp, as I expected.
The sleep logic works. It computed about an hour from the reset time, and you stopped it correctly.
Hint for the 1000-result question: slice the search by created:START..END date ranges until each slice has fewer than 1000 results. The search response includes issueCount, which tells you whether a slice is too big.
a list holds all 1000 issues in memory before you can use any of them. A generator hands them over one at a time, so we can write each page to the database as it arrives and stop early. therefore iter_issues uses yield instead of building and returning a list..


yield: a list holds all 1000 issues (with bodies) in memory before you can store any of them. A generator lets us write each page to the DB as it arrives.
Smarter use of 5000 points: we don't need every issue. Cap issues per repo (so event repos don't dominate), vary the slices (languages, ages), and re-observe the same issues over days. Re-observation is what gives us outcome labels. Bulk history comes from GH Archive at M3.

linked_pr_count is capped at 5 because we asked for first: 5. A note for decisions.md: it undercounts crowded issues.

A local Windows Postgres owned port 5432, so Python was connecting to the wrong database. earlier docker compose exec commands worked because they run inside the container.

Counting cost:  remaining points went 4965 → 4961 across the crawl test and one test_client.py call. So slicing used only a few points, and counting is cheap. Page fetches are still unmeasured.

Cost per page is about 1 point. Remaining went 4992 → 4986 across the run, which includes the cheap count queries and the measuring query itself. This is my estimate from the numbers, so we'll re-measure after the next change.
  
  and
  
The slice count moved from 516 to 511. Issues were closed or relabeled between runs. The data changes under the crawler, which is why snapshots exist.

Before: 7 runs in issue_snapshots (and notice 2026-12-16 19:23:11.15079+00 | 50 was already an earlier interrupted run).

During: Hit Ctrl+C (KeyboardInterrupt) mid-flight on page 3 right after stored so far: 50.

After: A new row appeared at the bottom—2026-12-17 08:25:05.696418+00 | 50—confirming the 2 committed pages (50 snapshots) survived the crash while the interrupted 3rd page was cleanly discarded.


open question: should a repo that has 200 "good first issue"s count the same as a repo with 2? (Hint: think about what the ranker could learn from a repo that mass-labels everything.)
no, they shouldn't count the same. A repo with 200 "good first issue" labels is often mass-labeling or automated (earlier we saw labels like agent:review, which suggests this). Useful features are the repo's GFI count and the fraction of its open issues labeled GFI, and we should cap issues per repo when sampling training data.

Cost: the whole run went from 5000 to 4995, so about 5 points for 4 pages plus the count queries. Adding comments didn't make pages expensive.

The suspicious comments we found earlier ("Reviewed against the current rules...") came from OWNER and CONTRIBUTOR accounts, and those are typed User. My hypothesis is that automation running under a personal token looks like a human to GitHub, so author_type alone won't catch it. We'll need text-pattern features too (repeated near-identical comments, commands like /claim). will add that to docs/decisions.md.


Open question for it: if we want ~10k issues but at most 3 per repo, where in the code would I enforce that limit? (Hint: before storing, or after?)
-> 
enforce it when building the training set (an SQL query at M3), not while crawling. The cap is a modeling decision we may change, and raw data lets us change it without recrawling.


every issue we have is from the last few weeks. Ghosts are mostly old issues, and a model trained on fresh ones can't learn what stale looks like.

The pipeline works, and more rows are one command away, so blocking on 10k would only delay the learning. We'll run bigger crawls whenever we want.

Dataset: 1,162 issues, 603 repos, 1,152 comments, 1,674 snapshots, spread over 2 years.

For issues older than 90 days, the average comment count is 2.5 versus 0.4 for newer ones, and 22\% have assignees (163 of 746) versus 11\% (46 of 416). That is the ghost-classifier signal we hoped to see, though one sample can't prove causation.

Two small things to remember:
March shows 190 fetched but 189 stored. My guess is one search result came back null and crawl skipped it, but I haven't verified that.
Each date slice took the first 300 results in GitHub's default ordering, not a random sample. That's a bias to note in docs/decisions.md.

Open question for it: given the data you just saw, write down three rules you'd use to throw an issue out for certain, and one rule I'd be tempted to add but shouldn't. (Hint for the last: which obvious-looking signal did we already see lie to us?)
-> Safe rules to throw an issue out: issue is CLOSED, repo is archived, issue is locked, and an open linked PR exists.
The tempting rule I shouldn't add: "assignee_count = 0 means available" (or "has a /claim comment means taken"). We saw informal claims with zero assignees, and four people typing /claim where only one was assigned.

Hard-reject (certain):

Issue is not OPEN.
Repo is archived (14 in your data).
Issue is locked (16).
Latest snapshot shows an open linked PR (174 were ever seen with one, so the rule must use the latest snapshot only, since those PRs may have closed since).

Don't hard-reject: assignee_count > 0 (209, or 18%). We saw stale assignees on years-old issues, so it becomes a feature the classifier weighs. The same goes for claim comments.

assignees: 0 does not mean available (informal claims are common)
Many /claim comments don't mean claimed by you
closedByPullRequestsReferences catches linked PRs, and the timeline misses them
Some comments look automated, which would break "recent activity" features (author type still unchecked)
Our samples were biased toward fresh issues, so the crawler needs varied queries
Store raw data, so we can change our minds about noise later

M2 has started
LEFT JOIN LATERAL ... LIMIT 1 means "for each issue, take its newest snapshot." The LEFT keeps issues that have no snapshot


ps = start a new chat so make project md and decisons thing very clear


$ python scripts/apply_rules.py 
total: 1162
PASS            972
open_pr         174
archived_repo   14
locked          2

open_pr = 174 equals "ever seen with an open PR" = 174 because all crawls happened within a few days, so no linked PR changed state between snapshots. After weeks of recrawling, "latest" and "ever" will diverge, and the rule already uses the right one (latest).
Only 2 locked showed, though 16 exist. reject_reason reports the first matching rule, and archived_repo comes before locked. 16 − 2 = 14, which matches the 14 archived rows, so the data is consistent with every archived-repo issue also being locked. I haven't checked this directly.
PASS is 972 = 1146 − 174, which matches your SQL count minus the open-PR rejects. The rules do what we intended.

Baselines: one change to my plan

All your issues came from a good first issue search, so a "GFI label" baseline would be identical to random. I'm swapping it for a "fewest assignees, then fewest comments" baseline, which is the naive way to guess "unclaimed."

newest and fewest_claims returned identical top 3. Many issues tie at 0 assignees and 0 comments, and fewest_claims has no tie-breaker, so ties fall back to load order. I listed this as an open item. We'll fix it before scoring the baselines.
Your prediction question went unanswered, and that's fine. The finding above is the answer to "will they overlap?"

The frame: a label has to be an event after the moment the features were frozen. So every label needs two things:

an anchor time t (the snapshot the features come from)
a horizon W (we look at what happened in (t, t+W])

Features come from data ≤ t, and the label comes only from what happens after t. That is the leakage guard in practice.
It means never let the model cheat by peeking into the future.
Candidate outcomes (each observable on GitHub, none of them one of our features):

Preempted: someone else's PR is linked to or opened for the issue within W.
Dead-closed: the issue is closed with no merged PR (not planned, duplicate, stale bot) within W.
Zombie: the issue is still open at t+W, with no linked PR and no state change.
Resolved: the issue is closed by a merged PR.
From the newcomer's side, a ghost is an issue where they'd spend effort and couldn't get a merged PR through no fault of their skill.
Look at the core equation. Availability and "maintainers respond and merge" are separate factors with separate models. Slow is not the same as dead, so think about which outcomes belong to which factor.
Anything that needs t+W to have passed has no label yet (censoring). That is why step 3, re-observing issues by id, is needed.
Unverified: whether the open-only crawl plus re-observation can see outcome 1 reliably. It depends on the closedByPullRequestsReferences coverage gap already in our open questions.

What goes in the "ghost" label (Availability): Outcomes 1 (Preempted) and 2 (Dead-closed). Both are cases where a newcomer would put in effort and have no real shot at merging—either someone else already took it, or maintainers closed it without a PR. (Caveat: outcome 1 still depends on verifying whether closedByPullRequestsReferences catches linked open PRs reliably.)

Where Outcome 3 (Zombie) goes: The responsiveness/merge model, not ghost. Slow isn't the same as unavailable—an open issue with no PR or state change after W might just be in a slow-moving repo, so lumping it with closed/taken issues would blur availability and maintainer responsiveness.

Choice of W: 30 days. It's long enough for normal contributor/maintainer turnaround and preemption to play out, yet short enough that right-censoring doesn't freeze your dataset for months while you wait to re-observe issues by ID.


Consequence (unverified in our data, but standard): one issue can produce several anchor rows. Time-based splits must therefore also keep an issue's rows on the same side of the split, or neighboring anchors of one issue leak into each other.

we have no labels until mid-January if we only re-observe by id. pro and one con of backfilling from GH Archive instead, thinking about what we can reconstruct about the issue at a past t versus what we only know now. (Hint: our features include assignee count and the newest 10 comments.)

Pro: We get thousands of historical, non-censored labels immediately (since past t + 30 days windows have already happened) instead of sitting blocked until mid-January waiting for our live snapshots to age.

Con: We can't faithfully reconstruct exact point-in-time features from GH Archive alone—risking data leakage or broken state. GH Archive only logs public event streams, not full periodic snapshots. Current-state fields we rely on (like exact assignee_count, the newest 10 comments, repo stars, or edited titles/bodies/labels) are hard or impossible to rebuild accurately for a past t—for example, you might miss earlier comments/assignments that happened before the backfill window, or accidentally leak the current state from today into a past anchor.

Features rebuilt this way may differ systematically from the live-crawled features we'd use at serving time (train/serve skew). The model learns on reconstructed inputs and is used on crawled ones.

A hybrid option to weigh: use live re-observation as the trusted, point-in-time set (small, delayed), and use GH Archive only for the repo-level responsiveness model, where PR events (opened, merged, time to first review) are native and need no state reconstruction. That fits the equation: the ghost model needs point-in-time issue state, the merge model needs PR event history.

our crawl is search-driven (label:"good first issue" is:issue state:open). Once an issue closes, it drops out of that search and we never observe the close. That's exactly the event the ghost label needs (outcome (b)). Daily run_crawl.py alone gives us anchors but loses the outcomes for the issues that matter most.

So the scheduled job needs two parts:

Discover: the existing search crawl, to add new open issues.
Re-observe by id: fetch every issue already in issues directly by node_id (GraphQL nodes(ids: [...])), so closed issues still return state: CLOSED and a snapshot gets written. This is the missing step 3 from the plan, and it is the real work of M3.

Mark the anchors: a snapshot only counts as an anchor if the issue passed the hard rules at that time, so the label builder filters on that later. No new column needed yet.
Don't cap age diversity away: keep the old-issue slices in the crawl, since ghosts are mostly old.
Cost (unverified): nodes(ids:) accepts up to 100 ids per call. At ~1,162 issues that's about 12 calls per day, which should be cheap. We should re-measure the point cost.
Scheduler: Windows Task Scheduler is fine for now; a daily laptop run misses days when it's off, and that is acceptable because gaps only thin the anchors.
Rate limits: secondary limits are still unhandled, so keep batches small and sleep between calls.

1. Trap (unverified, check in the docs and in crawler.py): I believe closedByPullRequestsReferences has an argument includeClosedPrs that defaults to false. If so, your state == "MERGED" check never fires, because merged and closed PRs are filtered out before we see them. The same goes for the abandoned-PR feature closed_unmerged_pr_count. Send me the query text so we can see whether it passes the argument. This might also mean our current linked_pr_count means "open PRs only", which would change what the hard rule is actually checking.

2. stateReason is diagnostic, not a label input. Look at the agreed definition: (a) any PR, or (b) closed without a merged PR. Together these mean any close is a ghost, whether by merged PR or not. state == CLOSED is enough for the label. We still store state_reason to analyze what kinds of ghosts exist (not planned, duplicate, completed with no PR), but it doesn't change the label.

3. Mechanics:

nodes(ids:) takes our node_id column, not databaseId. Request id and databaseId both, and skip null entries, as you noted.
The schema needs ALTER TABLE issue_snapshots ADD COLUMN ..., because CREATE TABLE IF NOT EXISTS won't change an existing table. We write that after seeing the crawler.

with only counts, you can't tell whether a PR is new or was already abandoned before t. So add a per-PR table.

Question: if the probe shows default returns no merged PRs for closed issues, how does our existing open_pr hard rule change meaning?

Answer: it doesn't, because open PRs are exactly what the default returns and exactly what the rule rejects. Only the new features and the label need the wider query. Nothing already built is invalidated.

the argument includeClosedPrs exists (no error), and merged PRs already show up by default. So my "merged PRs are filtered out" worry was wrong, and outcome (a) is not blind to merged PRs. All 10 rows were merged, so the probe says nothing about closed-unmerged (abandoned) PRs, which is the only thing the argument could add (unverified, from memory of the docs). Adding includeClosedPrs: true is a harmless superset, so we add it now and check later that CLOSED-unmerged rows appear in the new table.

Question: closedByPullRequestsReferences is first: 5. For the label, what's worse, undercounting PRs on a crowded issue, or missing one? Answer: neither hurts the label. It is ghost = 1 if any PR exists, so five already decides it. The cap only blurs count features like linked_pr_count on crowded issues, which we already noted in decisions.md.

Question: UPSERT_PR never updates created_at. Why is that safe? Answer: a PR's creation time never changes, so the first value stored is the correct one. Updating it would only add a way to corrupt the "after t" rule.

Design points:

nodes(ids: [ID!]!) returns null for deleted issues, so we skip nulls.
100 ids per call (unverified limit, from memory of the docs). We use 50 to be safe on node cost.
One observed_at per run, one commit per batch, same as crawl.
The selection of ids is a SQL query, so we can later restrict it, for example to issues not yet CLOSED. For now it takes all open issues, because a closed issue already has its outcome.

Question: why does the runner select only state = 'OPEN' issues? Answer: the issues.state column is overwritten on each upsert, so an issue we saw close is already CLOSED there and its outcome is recorded in snapshots. Re-fetching it would add rows but no new label information. The catch (unverified): if a closed issue is later reopened, we'd stop watching it. Rare enough to accept for now.

Reading your output:

The built query tail has balanced braces, so the SEARCH slicing worked.
My prediction was wrong, and it's good news. The 3 issues came back CLOSED COMPLETED, not OPEN. They were open when crawled and have since closed. That's the event the search crawl can never see, and by-id re-observation just caught it.
Snapshots went 1747 to 1847, exactly +100, so no null nodes came back.
issue_pull_requests has 25 rows, more than my "small or 0" prediction. The PR fields were never stored before, so those 25 are the first PR history we've captured.
The baseline was 1747, not the 1674 in PROJECT.md, so more crawl runs happened since that was written. This is harmless, and we'll refresh the number in the handoff.

Reading your output:

closed_after_open = 0 and no CLOSED snapshots are my mistake. I said by-id re-observation "caught" the 3 closed issues, but check_reobserve.py only prints, it never stores. The 100-issue run most likely didn't include them (it orders by id, while the check used an unordered LIMIT 3, unverified). So we have no closed outcome in the DB yet.
The full run crashed at batch 12, after 550 issues, with NOT_FOUND for 3 ids. Batches commit one by one, so the 550 are safe (1847 to 2397). My "skip nulls" advice was incomplete. GraphQL returns null for the missing node plus an errors entry, and run_query raises on any errors key, so the whole batch dies.
Those 3 ids no longer resolve, so those issues were probably deleted, or transferred to another repo and given a new id (unverified).
The PR table now has 10 CLOSED, merged = false rows. Closed-unmerged PRs are being captured, which is what closed_unmerged_pr_count needs.
One MERGED PR is linked to a still-open issue. The hard rules don't reject that, and I haven't checked whether it should be a feature or a rule.


Predict: the run finishes with not found at 3 or a bit more. issues shows some CLOSED rows, at least the 3 dsa-cheatsheet issues unless they are among the not-found ones. Paste the final progress line and both outputs.

Open question for labeling (add to PROJECT.md): an issue that vanishes (NOT_FOUND) is neither open nor closed. It was removed or moved, so a newcomer could not work on it, which argues for ghost = 1. That is unverified (a transfer keeps the work alive under a new id). For now we only count them and don't label them.

Question: why did closed_after_open show 0 even though we saw closed issues? Answer: the check script printed them without calling store_issue, and the capped 100-issue run most likely missed them. A snapshot only exists if the runner stores it.

11 tests passed and the commit is in.
The full run finished: 1,162 issues re-observed, 3 not found. The 3 were already gone at batch 12, so the fallback behaved as predicted.
issues now has 23 CLOSED rows, so we have real outcomes for the first time.
The closed-issue split: 16 closed with a merged PR, 5 COMPLETED with no merged PR, and 2 NOT_PLANNED. All 23 are ghost = 1 under the agreed definition.
These closes happened within days of our anchors. Per the maturity rule, they stay unlabeled until t+30.

Question: why didn't the 11 tests that passed earlier catch this? Answer: the old tests never ran run_query itself, since they patched around it. test_github_client.py is the first test that exercises the real function, and it caught the bug on its first run.

13 tests pass and the run finishes cleanly, with not found: 3 and a single warning line instead of five. The partial-result fix works on real data.
done: 1139, not the 1162 I predicted. That's my miss: the runner selects only state = 'OPEN', and 23 issues are now CLOSED, so 1,162 - 23 = 1,139.
The 3 vanished issues are still OPEN in issues, so every run re-asks for them. This is harmless for now. We'll add a "vanished" marker when we decide how to label them.

daily job (re-observe, then discover)

Re-observe runs first so closes are captured before discovery adds new rows. Discovery only looks at issues created in the last 3 days, since older issues are already in the pool and re-observation keeps watching them. run_crawl.py wasn't attached, so I call crawl() directly with explicit values. Change them if your script uses others.

Question: why discover only the last 3 days instead of all history each day?
Answer: re-observation already refreshes every known issue by id. Re-searching all history would only re-fetch the same rows, and the 1000-result slicing would cost many more points.

Evaluation of the results:

1. The daily job works end to end. The second manual run (12:24:42 UTC) finished: re-observed 1139, not found: 3, discovered 0, daily done. The first run (12:23:54) was killed by your Terminate batch job (Y/N)? N / Ctrl+C, so its traceback is a KeyboardInterrupt inside a socket read. It is not a bug. It also shows the 350 committed issues were safe, as designed.

2. discovered 0 is suspicious (unverified). Possible causes, in order of likelihood:

The crawl dedupes nothing: crawl() only counts nodes it stores, and a 3-day window of GFI issues should return some. Zero means either slice_queries returned no slices or the query matched nothing.
Windows-only: none that I can see, since the same code worked before.
Genuinely no new issues in 3 days is unlikely, given ~1,162 issues over 2 years (about 1.6 per day).

Predict: 3 days gives a small number or 0, 14 and 60 give larger ones. If 3 days is 0 but 14 is not, the job is fine and the window is just quiet (or all new issues are already stored from earlier crawls). If everything is 0, the query or token has a problem, so paste the output.

3. Task Scheduler result. Last Result: 0 is success, and the task is registered for 20:00 daily. Two caveats:

Last Run Time shows 17:58 local, but the log timestamps are 12:23 to 12:26 UTC. That is consistent with IST (UTC+5:30), and 17:58 is the schtasks /Run trigger. Its output should be a third block in logs\daily.log.
The log you attached is the manual type logs\daily.log content with a cmd transcript pasted into it. I can't confirm from it that the scheduled run itself wrote its lines. Look at the end of logs\daily.log and confirm a new block starting around 12:28 UTC.

4. A real risk: Power Management: Stop On Battery Mode, No Start On Batteries. On a laptop (your task name is ARCEUS_OMEN), the 20:00 run is skipped or killed when unplugged. Logon Mode: Interactive only also means it runs only while you're logged in. Fix it in PowerShell (not Git Bash):

Question: why can't we use the snapshots from this afternoon's repeated runs as independent training rows? Answer: they share nearly identical features and the same future outcome, so the model would see the same example many times and the evaluation would look better than reality. One anchor per issue per day (or fewer) keeps rows honest.

Predict: discovered is about 500 (the cap), and issues grows from 1,162 to about 1,660. The 3-day window holds 6,831 matching issues per check_discover.py, so the 500 cap will always bind. That is far more than the 1.6 per day I guessed earlier, so my "a few dozen" prediction was wrong. The cap order is GitHub's default, not random, which is the known bias in decisions.md.

Go: discovered 500 and issues = 1,662 (1,162 + 500) confirm the daily job works

One more bug, worth fixing before it bites. The three-day window only returned slice 2026-12-18T12:48..21:48. The cap hit inside the first (oldest) slice, so each day we only ever discover the oldest 500 of 6,831, and the newest issues are never reached. Not urgent for the handoff, so I'm noting it as an open item rather than fixing it now.

Open items to carry into the handoff:

The daily discovery cap takes the oldest slice first, so newest issues are skipped.
The 3 vanished issues are re-requested every run.
Many same-day snapshots exist, so the label builder needs one anchor per issue per day.
Daily task: confirm the 20:00 run appends its own block to logs\daily.log.

if we only switch on newest-first and keep the 500 cap, and the newest slice holds about 800 issues, which part of your 3-day window gets sampled?
With newest-first and the 500 cap, you sample the newest 500 of the newest slice and nothing else. Nothing older in the window is reached. Worse, the 3-day window overlaps with yesterday's, so you'd re-fetch mostly issues you already hold. Newest-first alone only moves the bias. We need a per-slice cap so each slice contributes a little.

in run.py in crawl function
Two things changed here. seen now counts only stored (non-null) nodes, which should also fix B12, so discovered stops overcounting. And the per-slice cap is checked per page, so it can overshoot by up to 24 (a page is 25).

the 3-day window held 11 slices. With per_slice=50 and the 500 cap, how many slices get touched before the cap hits, and what does that say about the right per-slice number?

Question: check_discovery needs window_count. Which function in crawler.py already gives it, and what query string would you pass?
Answer: count_issues(q) in crawler.py. Pass the same string crawl searches: f'{BASE_Q} created:{_fmt(start)}..{_fmt(end)}', built from the same start and end as the crawl.

Predict: does the data survive the recreate? (Hint: look at volumes:.) Unverified: whether Docker Desktop being fully off is handled. --wait fails fast in that case, so the bat exits with a message. It doesn't start Docker Desktop for you.

Predict: discovered lands between 500 and 524 (hint: the per-slice and cap checks run per page of 25), and issues grows by about that much minus issues we already held. Which slice's issues appear that were never stored before?

B1 is fixed (verified). The run touched 10 newest-first slices, 50 issues each, and stopped at exactly 500 of 8,555 in the window. Today's earlier run (oldest-first, 2026-12-20 slices) shows the old bug on real data.

My prediction was off. I said discovered would land between 500 and 524, but it was exactly 500. 50 is a multiple of the page size (25), so each slice stops after two pages and the cap hits exactly. The overshoot only appears if PER_SLICE isn't a multiple of 25.

Which issues were new? The 12-21 to 12-23 slices, which no earlier run had reached. issues went 2,175 to 2,675, exactly +500 (the 2,175 is my arithmetic from 1,662 + 513, unverified). So none of the 500 were already stored.

New bias: the 10 slices touched hold 6,720 issues, but we took 50 from each. A 390-issue slice is sampled at 12.8% and a 967-issue slice at 5.2%. This is even sampling per time slice, not per issue. Note it in decisions.md.

B16 is verified for the manual run: the log shows Running / Waiting / Healthy before daily start. The data survived the recreate (the named volume pgdata holds it, and the count kept growing).

B2 is only half confirmed. The log has a 14:30 UTC (20:00 IST) block on 12-21 but none on 12-22, so the task fired once and missed the next night. The 09:35 and 09:37 UTC blocks are your manual runs



Q. is importing _fmt OK?

No. A leading underscore means "private to this module", and run_daily.py building the query string itself lets it drift from the string slice_queries builds. That is how the "iissue" typo happened. Fix: one public window_query that both use.

Question: PER_SLICE=50 and DISCOVER_CAP=500 are hard-coded. If the window has 20 slices tomorrow, what happens, and what is the simplest fix?
Answer: the cap hits after 10 slices, so the 10 oldest are skipped again (the B1 bug in a smaller form). The simplest fix is per_slice = max(25, cap // slice_count). That needs the slice count before crawling, which means materializing list(slice_queries(...)). It costs only count calls, which are nearly free. I'd add it after the anchor builder, since discovery is now good enough.

B2 is now understood (verified from the output). Last Result: 267009 means "task currently running", not an error. Last Run Time is 24-12 12:41, which is not 20:00. That is -StartWhenAvailable catching a missed night after you booted, so the task works without 20:00 being fixed. It is still running now.

B17 is mostly explained. issues is 3,175 (250 CLOSED, 2,925 OPEN). That is 2,675 + 500, so a 500-issue discovery ran again since your last count (unverified, probably the 12:41 run). The closes cluster in a few repos (Aframp 23, two Soroban-Cookbook repos 16 and 15, and so on), which looks like event or bulk-close behavior and not a bug. Closes concentrated in a few repos also make the per-repo cap more important. Whether those closes were merged or not isn't known yet.

The 5-minute delay gives Docker Desktop time to start. Overlap is handled because the default is to ignore a new start while one is running (unverified, check Multiple instances in the query). A second run on the same day only adds duplicate snapshots, which B5 already covers.

Make daily.bat wait for the Docker engine. --wait fails fast if Docker Desktop is still starting. I use ping for the pause because timeout can fail under Task Scheduler (unverified).

Question: why add a logon trigger when -StartWhenAvailable already catches missed runs?
Answer: StartWhenAvailable fires whenever the scheduler decides, which was 12:41 this time, and a missed run depends on the 20:00 slot having been missed. A logon trigger is predictable: every day you log in, one run starts about 5 minutes later.

The 12:41 run finished (verified). The log ends with discovered 500 (window has 10006) and daily done, and Last Result is now 0. So B2 is closed: the task runs on its own, and the catch-up works when 20:00 is missed.

Both triggers are registered (verified). The query shows a Daily 20:00 entry and an At-logon entry. The 5-minute delay isn't visible in this output (unverified).

B17 is explained (verified). The 250 closed issues are 240 COMPLETED and 10 NOT_PLANNED. The closes are not a bug. They are concentrated in event-style repos, which fits a bulk-close pattern. The 240 COMPLETED includes closes with and without a merged PR. We can split that once the anchor builder exists.

-Earliest or latest snapshot per day? Earliest. A later same-day snapshot may already reflect events that happened after the first one. Unverified in practice.
-Which "day"? UTC date of observed_at. IST would split one UTC day into two.
-Do old snapshots (NULL in merged_pr_count) qualify as anchors? Yes for the label side, because the label uses issue_pull_requests and later snapshots. They are limited as feature sources (B4).
-Where do the hard rules apply? At anchor time, on that snapshot's own state. But locked and is_archived live on issues and repos (overwritten), not in snapshots. So we can only apply them as of now, not as of t. That is a leakage risk, and a real limitation. I'll log it as B18.

Predict: anchors is much smaller than snapshots. Roughly how many anchors per issue per day, and what is min(anchor_day)? That answers the open "earliest anchor date" item, and so when the first 30-day labels mature.

Question: the hard rules (archived, locked, open PR) are not in the view yet. Why is the open_pr rule fine to apply per anchor but locked is not?

->open_pr_count is stored in each snapshot, so it is known as of t and is safe per anchor. locked and is_archived live in issues and repos and get overwritten, so they only tell us the state now. Applying them to an old anchor leaks the present into the past. I'm logging this as B18. It's a small effect (2 locked, 14 archived) but it's a leakage source. The fix is to snapshot those two flags from now on. Whether open_pr_count kept the same meaning in old snapshots is unverified (B4).

Triggers verified. The logon trigger has PT5M, MultipleInstances is IgnoreNew, and StartWhenAvailable is True. Set-ScheduledTask didn't reset the battery settings. B2 is closed.

Docker wait is only partly verified. The log shows Healthy then daily start, but no docker engine not ready line. I can't tell whether you started Docker within the wait loop or whether it came up on its own, so treat the loop as unverified until you see it retry.

Anchors, my prediction vs the data:

21,104 snapshots became 9,381 anchors. That's about 2.25 snapshots per anchor, so B5 was real.
min(anchor_day) is 2026-12-16, which confirms the guess in PROJECT.md. The first W=30 labels mature around 2027-01-15 (12-16 plus 30 days, and only once a later observation exists).

There are only 7 distinct days across a 9-day span, so 2 days are missing. 12-22 is probably one (the log had no block).

The 7-day labels from the earliest anchors are already mature, so we can build the label logic now and check it on real data. A view can't take W, so I use a SQL function.

Design (my answers up front):

A PR counts only if created_at is in (t, t+W].
A close counts if issues.closed_at is in (t, t+W]. I use closed_at, not snapshot times, because closed issues stop being observed after the close.
ghost = 0 needs an OPEN snapshot at or after t+W. This keeps vanished issues (never observed again) unlabeled, not falsely negative.
Maturity: only anchors with t + W <= latest observation.

30d has 0 mature rows.
7d has far fewer mature anchors than the 9,381 total, because only anchors from about 12-16 to 12-17 are old enough.
mature is larger than labeled. Why? (Hint: closed issues stop being observed, and so do vanished ones.)

Caveats (unverified):

The 7-day rate comes from the earliest anchors, which are old-issue-heavy and from only 1 to 2 days. It is a sanity check, not a result.
The hard rules aren't applied yet, so anchors that already had an open PR at t are included.
A PR created before t but linked after t is still invisible (the known gap).

Question: the 7-day rate on a set of anchors is always at most the 30-day rate on the same anchors. Why, and why can't we use the 7-day rate as a 30-day estimate?
Answer: a longer window can only add events (more PRs, more closes), so the rate can only go up. But the 7-day set is a different, earlier subset of anchors, so the two rates aren't comparable until the same anchors mature at both horizons.

7d: 214 mature anchors, 213 labeled, ghost rate 0.089. My prediction was right that 30d has 0 mature rows. That 14d is also 0 is a miss on my side: I didn't predict it, but it follows from the earliest anchor being 12-16 and today being 12-25.
The 7d rate is only a sanity check. It comes from 214 anchors on the earliest days, which are 12-16 to 12-18 (114 + 1,148 + 13, and only some are old enough). The hard rules aren't applied, and the sample is small.
Anchor days are uneven. 12-19 and 12-22 are missing, and 12-24 has 3,873 versus 114 on 12-16. Most anchors are very recent and will mature last, so the early labels are a small, unrepresentative slice. Mature anchors are 214 of 9,381 (about 2%).
mature 214 vs labeled 213: one anchor has no resolving evidence (my hint: it was never seen open again and didn't close). That's the vanished or stalled case working as designed, but I haven't inspected the row.

Status: M3 is in progress on m3-labels (7bd1bd5, which matches what I cloned). The label rule, PR table, re-observation, daily job, anchors view and anchor_labels(w) are built, and the P1 list is empty. Hard rules per anchor are next, then the feature builder.

B18 decision: snapshot both flags from now on

I recommend adding locked and is_archived to issue_snapshots. Old rows stay NULL, meaning "not recorded", and NULL passes the rule. We accept a little noise in old anchors instead of leaking the present into them.

open_pr_count can be used on old snapshots: git history shows it has always counted state == "OPEN". One remaining risk (not observed): with closed PRs now included, they could fill the first: 5 slots and hide an open one.

Q: Why not reject old anchors using today's flags? An issue locked after t was available at t. Removing it uses the future to choose training rows.

Q: Why would that be a bug? An issue that closed after t+7d was still open at t+7d, so with no PR in the window it should be ghost = 0. anchor_labels only accepts a later OPEN snapshot as proof, so it returns NULL. That drops real negatives and pushes the ghost rate up. I found this by reading the SQL; your rows will show whether it actually happens.

Q: Why set locked to True while archived stays False? With two different values, the test also catches the fields being swapped.

Both predictions held, and the label bug is real:

4 rows, closed after due: these were open at t+7d, but the function returns NULL when it should return 0. We fix this right after B18.
3 rows, pure_brew: not seen since 12-17, so they stay NULL, which is correct. They're probably your 3 NOT_FOUND ids (unverified).

Q: Why no DEFAULT FALSE? It would mark every old snapshot "not locked", which we never observed.

Q: Will the fix be as simple as "closed_at after t+w means 0"? Yes, as one more branch placed after the two ghost = 1 checks, so a PR inside the window still wins. A reopened issue could have lost an earlier close (B7, unverified).

Q: Why dates in 2000 and negative ids? The anchors are already mature, and the ids can't collide with GitHub's. ROLLBACK removes the rows.

Q: Does a PR inside the window still win over a later close? Yes. The CASE takes the first matching branch, and case -3 checks exactly that.

every row is ok in both tables. Rerun the "before" query: anchors should drop, by roughly 10 to 20% (a guess from the earlier open-PR reject rate).

Q: Why filter after picking the day's earliest snapshot? The anchor stays "the first observation of the day". If that one fails, the day is dropped, as case -5 shows.

Step 1 is done and committed (dea7f62). All nine SQL cases pass, and the hard rules cut anchors from 18,061 to 15,344 (about 15%, within the guess).

7d labels	before	after
mature	1,275	1,092
labeled	1,272	1,089
ghost rate	0.048	0.041

The rate is still only a sanity check, and it shouldn't be compared with the old 0.089, which came from a different anchor set and the old label logic. Old snapshots have NULL flags, so locked or archived repos aren't filtered out there.

Status

Done: B18 (flags snapshotted), the closed-after-window label fix, and hard rules per anchor. 21 pytest tests pass.
Open: NOT_FOUND ids went from 3 to 36 (B6, cause unverified). The SQL tests in tests/sql/ don't run under pytest, so run them by hand after any schema.sql change.
Next: "Still to do" step 2, the feature builder, using only data known at t.

B20 decision

store.py shows that B20 is partly wrong: author_association is not overwritten. It isn't in the upsert's update list, and I found no version in git history that updated it.

Column	Decision	Why
author_association	Keep, no change	Frozen at first sight, so known by every anchor
stargazer_count, pushed_at	Snapshot now; NULL for older anchors	A merge after t moves pushed_at, which leaks the outcome
title, body	Version on change (next commit); older anchors use the earliest stored copy	Accepted leak for old anchors, size unverified
primary_language	Accept the leak	Rarely changes (unverified)

First feature set
Now: age_days, comment_count, assignee_count, closed_unmerged_pr_count.
Next: human-only comment recency and author_association.
After text versioning: body length, checkboxes, file paths.

Question: should the two counts match? Answer: yes, because every fetched repo has a star count.

Question: why copy from issues when the next run would store text anyway? Answer: closed issues are never re-observed, so they would get no text at all.

Question: what breaks if this call sits above the UPSERT_ISSUE call? Answer: a new issue fails the foreign key, because its issues row doesn't exist yet. The fake connection wouldn't catch that.

Expect issues_with_text to stay at 4,964 and texts to be slightly higher, one extra row per edit since we last stored that issue. A discovery run in between would raise both.

The texts count didn't move, so my "slightly higher" prediction was wrong. 86 fewer issues were requested than last time (4,134 vs 4,220), which fits closes recorded by the previous run. The unit test shows the call is made and the run finished without SQL errors, so no stored title or body appears to have changed since we last saved it.

Commit part 2 with the commands above. For a free check after tonight's run, compare the two counts again before rerunning schema.sql, whose backfill would hide a gap. Newly discovered issues should have text rows too.

Question: why is comment_count read from the snapshot and not from issues? Answer: issues holds today's value, which includes comments made after t.

The new text storage works on real data. All 5,634 issues have text, and 5,658 rows means 24 newer title or body versions were caught. That settles my wrong prediction: the earlier run just had no changes to record. B20 is closed.

Done: B20 (stars, pushed_at and text versions) and the first anchor_features view, with 19,217 features for 19,217 anchors and 425 of them showing an abandoned PR.
Open: B6 (NOT_FOUND at 42), B19 (discovery cap), and the test_anchor_labels.sql check that shows nothing on an empty database.
Next: human-only comment recency and author_association, then body features.

What counts as a human comment? "Human" should describe who produced the comment, not whether it's useful.

Comment	Human?	Why
author_type = 'Bot'	No	GitHub says so
Automation on a personal account (same long text across many issues)	No	It fakes activity
/claim, /assign, "can I work on this?"	Yes	A person showing interest
Maintainer replies	Yes	Who replied can be a separate feature later
Deleted author (NULL)	Yes (unverified)	Nothing shows it was automated

The second row is the only hard one, so look at the data before picking a threshold.

1. Why not drop /claim as noise?
A fresh claim is real evidence that someone may be working on it. Dropping it would make a contested issue look quiet.

2. If we flag "same text on 5+ issues", which comments may we count?
Only those with created_at <= t. Otherwise later repeats change how an old comment is classified, which leaks the future.

3. What should recency be when there is no human comment?
NULL, not 0, since 0 would mean "just now". LightGBM handles missing values. NULL can also mean the newest 10 were all automated and an older human comment was never stored.

4. Is a comment's author_association point-in-time?
Not always. It is the value when we first fetched the comment, so for stored_late rows it could reflect a PR merged after t. The third query shows how many anchors are exposed. The 

My prediction of no Bot rows was wrong: there are 456 of 3,903. The older "0 Bot rows" note is out of date, so we'll fix it at the next docs update.

Repetition can't separate bots from people. The top repeated text is a claim ("I'm working on this one now", 39 issues), and a threshold would delete it. Some User accounts do look automated (tentoumushii, console-mojoadmin).
Coverage is good. No anchor with comments is missing them. 41 of 3,317 (1.2%) stored one late, which affects comment author_association but not created_at, so recency is safe.

Proposed rule (v1): human means author_type is not Bot. Automation on personal accounts stays as known noise. It looks small in this output, but I haven't measured its full size. Say so if you'd rather filter it now.

Question: why not c.author_type <> 'Bot'?
Answer: for a NULL type, <> gives unknown, so the row would be silently dropped. IS DISTINCT FROM keeps it.

4cc0970 looks good. All 19,217 anchors kept their row, 3,247 have a human comment time, and the smallest value is about 6.5 seconds, so nothing comes from after t. I didn't see the break-it run for the bot filter, so if you skipped it, do it now (remove the IS DISTINCT FROM 'Bot' line, reapply, expect FAIL, restore, reapply).

Why may this come from issues, when comment_count may not?
UPSERT_ISSUE never updates author_association, so it holds the first value we saw. comment_count is overwritten on every run.

Why keep the text instead of ranking it as 0, 1, 2?
A ranking assumes an order we haven't shown. LightGBM can treat it as a category.

1a is done and pushed (1b2c892). author_association has no NULLs across 5,634 issues: OWNER 3,271, CONTRIBUTOR 1,020, MEMBER 593, COLLABORATOR 552, NONE 198. My guess that NONE would be common was wrong. 58% of these issues were opened by the repo owner, so author_is_repo_owner in 1c may largely duplicate this.

1b: body features

We'll add body_length, checkbox_count and file_path_count, using the latest text at or before t, else the earliest copy. A "file path" needs a / and a known extension, so Node.js doesn't count.

Question

Why can't a plain WHERE x.observed_at <= a.t do the job?
Anchors older than the first stored copy would get no text and show a length of 0, which looks like an empty issue.

be19e7e is in, with all five checks ok and 19,217 rows. I didn't see the break-it run for the text ordering, so run it if you skipped it.

The leak is wide in exposure: 15,344 of 19,217 anchors (80%) read text stored after t. That doesn't mean 80% have wrong text. We caught only 24 newer versions across 5,634 issues, but over a very short window, so the real edit rate is still unknown. Note it in the docs, and compare results with and without body features in M4.

Question

Why might min(days_since_push) be slightly negative?
observed_at is set when the run starts, so a push during the run lands just after t. A few minutes is negligible. Don't clamp it with GREATEST(x, 0), because Postgres ignores NULL there and would turn "not recorded" into 0.

I propose 7 days: each label describes (t, t+7d], where t is the issue's earliest 7-day-mature anchor. A 30-day check isn't possible yet. This tests whether the label logic misses things, not whether 30 days behaves the same, so we'd re-check the same anchors in late January.

For each issue you'd record:

claimed_at_t (yes / no / unsure): was it already taken, judging only by what was visible at t?
hand_label, for the 7 days after t:
Not available: it was closed, any PR for it appeared (even one only mentioned in a comment), or a maintainer gave it to someone who still held it.
Unsure: someone claimed it or said they'd started, with no maintainer reply and no PR.
Available: none of the above.

Ignore anything on the GitHub page dated after t+7d.

How to sample
One row per issue, so repeated anchors don't count twice.
Half ghost = 1, half ghost = 0. At a rate of about 4%, a random 50 would hold only about 2 positives.
At most 2 per repo in each half, so event repos don't take over.
Blind and frozen: order by a hash, save the list once, and hide ghost until you've finished.

The limits: 25 per half gives wide error bars (23/25 agreement means roughly 75% to 98%), and these early anchors aren't representative of current discovery.

Questions

Why not copy the SQL rule when hand-labeling? You'd only be re-running the function by hand. Judging real availability shows what it misses, such as informal assignments.

Can we report one overall agreement number? Not the raw one, because the halves are forced to 50/50. Report each half, then weight them by the true label rate.

My prediction was wrong: ghost = 1 has 34 issues after the cap, so we can take 25 of each. The weights for later are 36 ones and 949 zeros (3.7% of 985 issues). I'm assuming the 7-day window and three label rules; object before you start labeling if not.

Why the 'mix' salt in the sheet's order? We picked the lowest hashes in each half. The zeros were picked from 680 candidates and the ones from 34, so zeros have much lower hashes. Sorting by the same hash would mostly reveal the answer.

Why save ghost now instead of recomputing later? A late-linked PR could change a label, and we want to compare against what the rule said at sampling time.

Question: row 5's PR was closed on Dec 23, so why is it still not_available?
Answer: the label asks whether someone took it during the window. A newcomer arriving after the PR closed would be a later anchor.

Question: if PR #316 was inside the window, do we just change the two labels and report 49/49?
Answer: no. You've now seen the key, so report 47/49 as the blind result and list the two corrections separately.

The automatic label was right on both disagreements. PR #316 was opened on 12-24 at 18:53 UTC and the issues closed at 19:02, both before the 19:08 deadline. In IST that's 00:23 and 00:32 on Dec 25, so the "after due" notes were a time zone slip.

Report it like this:

Blind: 47/49 (ghost = 1 23/25, ghost = 0 24/24).
After review: both disagreements were hand-labeling errors, giving 49/49. Leave the CSV as it is.

The claimed rows are the real noise. All 7 are ghost = 0, so 7 of 24 looked taken at t. Three are owner self-assignments, and  notes show PRs on the other four. Those four passed the "no open PR" rule, and we need to know why.
Question: should assigned issues now be hard-rejected?
Answer: no. Some of these assignments are over a year old, and a newcomer could reasonably ask to take over. assignee_count is already a feature; we document the noise instead.

They're missing: none of the 7 has a PR row in our table. Five had assignee_count = 1, so the features can see something. sotto-authenticator #248 and ruby-ui/web #149 look completely free in our data.

The likely cause is that those PRs mention the issue without being linked as closing it, so closedByPullRequestsReferences skips them (unverified). The same gap could hide a new PR and produce a false ghost = 0, although 24 zeros showed none.
Question: should we fix the PR gap before step 3?
Answer: no. It needs timeline cross-reference events and more API cost, and a mention doesn't always mean someone is working on the issue. Log it as a known limitation and measure it later.

Question: could we count every PR that mentions an issue?
Answer: not safely. It would also catch passing references and partial work, so measure it on a sample before changing the label.

Four decisions (my proposals)

1. Which horizon now? Use 7d as a dry run, with W as a parameter. It tests the split logic and says nothing reliable about 30d.

2. Cut and gap? Yes, use a gap of W. Train needs t + W <= cut, and test is cut <= t <= test_end. All training labels are then known before the test period starts.

This has a big consequence. If the latest observation is about 12-30, test anchors end around 12-23, so train can only reach about 12-16. The 7d split may be nearly empty today and should become usable around early January.

For 30d, mid-January brings labels but not a gapped split. The first one is possible around mid-February, with only 12-16 as training data. The baselines don't train, so they can be scored before then.

3. Issue on both sides? Keep it in train and drop its test anchors. Dropping it from train would use the future (that it stayed open) to choose training rows, and could nearly empty train. The cost is that test holds only issues not used in training, which skews it toward later discoveries.

4. Per-repo cap? 3 issues per repo on each side, chosen after decision 3, ordered by md5(issue_id::text || 'split-v1'). Keep all of those issues' anchors on that side. The order uses no outcome or feature. With fixed w, cut and test_end, the same data gives the same rows, though late-linked PRs or new backfill could still change them.

Don't split on these numbers yet: the 12-20 and 12-21 labels are biased. A positive can be labeled from a stored PR or close date, but a negative also needs an OPEN snapshot at or after t+7d.

Days	Mature	Labeled	Positive rate
12-16 to 12-18	1,092	1,089	4.1%
12-20	496	275	3.3%
12-21	1,366	426	37.6%

On 12-21, 940 anchors are unlabeled, probably mostly negatives nobody has re-checked, so 37.6% is far too high.

The likely cause is that the last run didn't re-observe everything: 12-30 has only 250 anchors, and 12-28 and 12-29 have none (cause unverified). I'd log this as B27: maturity is global, but proof of a negative is per issue.

Question: is a snapshot 9 days after t still valid proof for a 7d negative? Answer: yes. Open on day 9 means it was open on day 7, and PR creation dates show whether one appeared inside the window. Reopened issues are the exception (B7, unverified).

Proposed cut
Set	Anchors	Usable
Train	t + 7d <= 2026-12-25 00:00 UTC (12-16, 12-17)	now
Test	2026-12-25 00:00 <= t < 2026-12-28 00:00	after a full run on or after Jan 3, 17:15 IST

Question: what would Last Result: -1073741510 mean? Answer: the process was ended by Ctrl+C or by its console closing. It wouldn't say who did it, so shutdown, sleep and task settings are still candidates (unverified).

B28: -1073741510 means the last run was ended by Ctrl+C or its console closing. The 72-hour limit isn't the cause. 13:18 IST matches the 07:48 UTC run, which stopped after 300 snapshots. My best guess is that the task's console window gets closed, possibly by accident (unverified).

I left here 

