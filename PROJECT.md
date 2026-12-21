# FirstPR: project state

> Read this first, then `docs/decisions.md` (the "why"), then `docs/labeling_guide.md` (label rules), then `src/firstpr/db/schema.sql`.
> Last updated: 2026-12-21, mid-M3 (branch `m3-labels`, not merged, not tagged).
> **Start the next chat by fixing the bugs in "Bugs and risks" below, P1 first.**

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
- Repo: https://github.com/iArceus10/firstPr (pushed up to M2; M3 commits are local until you run `git push -u origin m3-labels`).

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

## Current state

### Data (Postgres) as of 2026-12-21
- **Re-measure before trusting any number below** with the SQL block in "Everyday commands".
- `issues`: 1,662 (1,162 from earlier crawls + 500 discovered by the first real daily run). 23 are `CLOSED`, the rest `OPEN`. 3 old issues no longer resolve (NOT_FOUND).
- `repos`: was 603 before the daily run, now higher (not re-counted).
- `issue_snapshots`: well above 6,000 (was 1,674 at the end of M2). Many runs on 2026-12-21 produced near-duplicate same-day snapshots. Snapshots from before M3 have `NULL` in `merged_pr_count` and `state_reason`.
- `issue_pull_requests`: 25 rows at the first check (14 OPEN, 10 CLOSED unmerged, 1 MERGED), more since.
- Outcomes seen so far: 23 closed issues = 16 closed with a merged PR, 5 `COMPLETED` with no merged PR, 2 `NOT_PLANNED`. They closed within days of our anchors, so they are **not labels yet** (maturity rule).
- Search volume check (good-first-issue, open, by creation date): 6,831 in 3 days, 27,231 in 14 days, 69,247 in 60 days. Our database is a tiny slice of that.
- Earliest anchors are from about 2026-12-16 (unverified, check `min(observed_at)`), so the first matured 30-day labels appear around **mid-January 2027**.

### Tables
`repos`, `issues`, `comments`, `issue_snapshots` (now with `merged_pr_count`, `state_reason`), `issue_pull_requests` (new in M3). See `src/firstpr/db/schema.sql`.

### Code that works
- `ingestion/github_client.py`: GraphQL client, retries with backoff, sleeps when rate limit is low, `GitHubError(errors)`, opt-in `allow_not_found` for partial results.
- `ingestion/crawler.py`: search query (now with `includeClosedPrs: true`, PR ids and timestamps, `stateReason`), pagination, date-slicing past the 1000 cap.
- `ingestion/store.py`: upserts repos, issues, last 10 comments, PR rows, and a snapshot per issue.
- `ingestion/run.py`: crawl loop, commits per page.
- `ingestion/reobserve.py`: by-id query (`nodes(ids:)`), field list sliced out of `SEARCH`.
- `ingestion/reobserve_run.py`: re-observes all `OPEN` issues in batches of 50, counts not-found ids.
- `filtering/rules.py` + `load.py`: hard rejects on the latest snapshot.
- `models/baselines.py`: `random_pick`, `newest`, `fewest_claims`.
- `scripts/run_daily.py` + `scripts/daily.bat`: daily job (re-observe, then discover last 3 days, cap 500), registered in Windows Task Scheduler as `firstpr_daily` at 20:00.
- Tests: 13 pass (`test_rules` 7, `test_store` 2, `test_reobserve` 1, `test_github_client` 3). `pyproject.toml` sets `testpaths = ["tests"]`.

### Repo layout (actual)
```
firstpr/
  PROJECT.md  README.md  docker-compose.yml  pyproject.toml  .env  .env.example  .gitignore  (logs/ ignored)
  docs/decisions.md  docs/labeling_guide.md
  scripts/   run_crawl.py apply_rules.py show_baselines.py run_reobserve.py run_daily.py daily.bat
             check_query.py check_reobserve.py check_discover.py probe_closing_prs.py + older exploration scripts
  src/firstpr/
    db/          schema.sql session.py
    ingestion/   github_client.py crawler.py store.py run.py reobserve.py reobserve_run.py
    filtering/   rules.py load.py
    models/      baselines.py
  tests/unit/    test_rules.py test_store.py test_reobserve.py test_github_client.py
```

### Daily job (how it works)
1. `scripts/daily.bat` starts the DB container, runs `scripts/run_daily.py`, appends output to `logs/daily.log`.
2. `run_daily.py` re-observes every `OPEN` issue by id (writes a snapshot, PR rows, catches closes), then discovers new issues from the last 3 days (cap 500).
3. Task runs only if the laptop is on, you are logged in, and Docker Desktop is running. Battery restrictions were removed (`-AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable`). A missed day only means fewer anchors.
4. **Not yet confirmed:** that the scheduled run itself wrote to `logs/daily.log` (see B2).

## Everyday commands
```bash
docker compose up -d                                          # start Postgres
docker compose exec db psql -U firstpr -d firstpr -c "SQL"    # query the DB
docker compose exec -T db psql -U firstpr -d firstpr < src/firstpr/db/schema.sql   # apply schema (safe to rerun)
python scripts/run_crawl.py       # crawl more (edit dates/caps in the script)
python scripts/run_reobserve.py   # re-observe all open issues by id
python scripts/run_daily.py       # what the scheduler runs
python scripts/apply_rules.py     # rejection counts
pytest -q                         # 13 tests
```
Windows (cmd or PowerShell, not Git Bash):
```bat
scripts\daily.bat
type logs\daily.log
schtasks /Run /TN "firstpr_daily"
schtasks /Query /TN "firstpr_daily" /V /FO LIST
```
Re-measure the data (run each with `docker compose exec db psql -U firstpr -d firstpr -c "..."`):
```sql
SELECT (SELECT count(*) FROM issues) issues, (SELECT count(*) FROM repos) repos,
       (SELECT count(*) FROM comments) comments, (SELECT count(*) FROM issue_snapshots) snapshots,
       (SELECT count(*) FROM issue_pull_requests) prs;
SELECT state, count(*) FROM issues GROUP BY 1;
SELECT min(observed_at), max(observed_at) FROM issue_snapshots;
SELECT state, merged, count(*) FROM issue_pull_requests GROUP BY 1,2;
```
Python scripts connect via `DATABASE_URL` in `.env` (port 5433).

## M3 progress and plan

### Done (all committed on `m3-labels`)
1. Ghost label defined (`docs/labeling_guide.md`): anchor t, horizon W = 30 days (a parameter), outcomes only, never features.
2. Per-PR table `issue_pull_requests` plus snapshot columns `merged_pr_count`, `state_reason`.
3. Crawl query widened (closed PRs, PR timestamps, `stateReason`), `store.py` writes the new rows.
4. Re-observation by id, with NOT_FOUND tolerance in `run_query`.
5. Daily job and Windows task. First real outcomes captured (23 closed issues).

### Still to do, in order
1. **Fix P1 bugs** (B1 to B3).
2. Anchor and label builder (SQL view or script): one anchor per issue per day that passes the hard rules, label from later snapshots plus `issue_pull_requests` (PR counts as "after t" if `created_at > t`), maturity rule (label only when `t + W` is observed).
3. Feature builder: issue, repo, comment-pattern features, **human-only recency**, `closed_unmerged_pr_count` (PRs with `created_at <= t` and `closed_at <= t`), difficulty features from the body.
4. Hand-label about 50 issues as available / not available / unsure (sanity set), noise reported honestly.
5. Time-based split, an issue never spans train and test, per-repo cap (planned 3) in SQL at build time.
6. Add a deterministic tie-break to `fewest_claims`, then score all baselines on matured anchors (earliest around mid-January 2027). Report the label rate at W = 7, 14 and 30.
7. Decide how the responsiveness label comes from GH Archive PR events (hybrid decision, see `decisions.md`). This can slip to M5.

**M3 exit test (proposed, not yet agreed):** anchors and labels build reproducibly from SQL, a time-split train/test set exists, all three baselines are scored against matured labels with the leakage rules from `decisions.md` section 6 respected. Merge to `main` and tag `m3-done` only then.

## Bugs and risks to tackle FIRST in the next chat

I cannot guarantee there are no other bugs. These are the known ones, each with how we found it.

### P1: fix before anything else
- **B1. The daily discovery never reaches the newest issues.**
  Evidence: the 2026-12-21 run showed one slice (`created:2026-12-18T12:48..21:48`, 873 issues) and stopped at the 500 cap, while the 3-day window holds 6,831 issues in 11 slices. `slice_queries` yields the oldest slice first, so each day only the oldest slice is sampled.
  Fix direction: walk slices newest first, and/or cap per slice, and/or shrink the window to 1 day; add a per-repo cap idea. Files: `crawler.py` (`slice_queries`), `run.py`, `run_daily.py`. Test with a fake `slice_queries`.
- **B2. The scheduled 20:00 run is unconfirmed (unverified).**
  Evidence: the log you pasted ends at 12:26:35 UTC, before the 17:58 IST (12:28 UTC) `schtasks /Run`. `Last Result: 0` only proves the task launched. The `Power Management:` line is blank, which we read as "restrictions removed" (unverified).
  Check: after 20:00 IST, `type logs\daily.log` must show a new block. Docker Desktop must be running. There is no failure alert yet.
- **B3. A typo in a query string fails silently.**
  Evidence: `BASE_Q` had `"good first iissue"`, so discovery returned 0 and the job still said "daily done".
  Fix direction: keep `BASE_Q` in one shared place, and make `run_daily.py` fail loudly when `count_issues` for the window is greater than 0 but `discovered == 0`.

### P2: fix before building labels
- **B4. `linked_pr_count` changed meaning (unverified).** Old snapshots were written without `includeClosedPrs` and with no `merged_pr_count`. New ones include closed PRs. Use `issue_pull_requests` for features, and check how old rows differ before using the snapshot column.
- **B5. Same-day duplicate snapshots.** Many runs on 2026-12-21. Not deleted. The anchor builder must take one per issue per day.
- **B6. Vanished issues are re-requested every run.** 3 ids return NOT_FOUND each time. Deleted or transferred is unverified. Count them, do not label them yet; add a marker once decided.
- **B7. Reopened issues stop being watched (unverified).** `reobserve` selects `issues.state = 'OPEN'`, and a closed issue that reopens is skipped.
- **B8. `ISSUE_FIELDS` is cut out of `SEARCH` by string search** (`rindex("}\n  }\n}")`). Editing the tail of `SEARCH` can break the by-id query silently. Add a test that the built `BY_IDS` has balanced braces and contains the key fields.

### P3: cleanup
- **B9.** `scripts/test_store.py` (old exploration script) has the same basename as `tests/unit/test_store.py`. `testpaths` hides the clash. Rename the script.
- **B10.** `iter_issues` and `iter_pages` in `crawler.py` are near-duplicates.
- **B11.** `fewest_claims` has no tie-breaker, and `newest` and `fewest_claims` returned identical top 3.
- **B12.** `crawl()` counts null nodes in `seen`, so `discovered` can overcount. The March 190-fetched, 189-stored gap may be the same cause (unverified).
- **B13.** Secondary rate limits are not handled. The point cost of re-observation (23 calls for 1,139 issues) and of the 500-issue discovery was never measured. `_wait_if_low` only runs after a successful response.
- **B14.** One `MERGED` PR is linked to a still-open issue. Not examined. It could be a feature or a hard rule.
- **B15.** Data counts in this file are stale after any run. Re-measure with the SQL above.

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

### D. Label design (this chat)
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

### E. Pull-request data and re-observation (this chat)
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

### F. Testing, tooling and operations (this chat)
- **Why did the 11 earlier tests miss the lost `return` in `run_query`?** They patched around it. `test_github_client.py` is the first test that runs the real function, and it caught the bug on its first run. Lesson: every new code path needs a test that executes the real function.
- **Why did `pytest -q` fail on `test_store.py`?** Two files with the same basename (`scripts/` and `tests/unit/`). Fix: `testpaths = ["tests"]` (and rename the script, B9).
- **Why discover only the last 3 days?** Re-observation already refreshes known issues by id; re-searching all history costs many more points for the same rows. (But see B1.)
- **Will the task run by itself every day?** Yes at 20:00, if the laptop is on, you are logged in, and Docker Desktop is running. A missed run starts when the laptop is next available. Unconfirmed in practice (B2).

### G. Unresolved checklist (carried over, with status)
- [ ] Are `databaseId`s unique across all of GitHub (issues, comments)? Unverified.
- [ ] What exactly does `closedByPullRequestsReferences` cover (closing keywords, sidebar links, both)? Still unverified. Default result includes merged PRs (probe). Capped at 5.
- [ ] March crawl: 190 fetched, 189 stored. Unverified (maybe B12).
- [ ] Do all 14 archived-repo issues also appear locked? Check with SQL.
- [ ] `author_type = Bot` returned 0 rows (44 comments). Hypothesis: automation under personal tokens shows as `User`. Need text-pattern features.
- [ ] Is `CONTRIBUTOR` sometimes a hidden maintainer? Hypothesis only.
- [ ] `fewest_claims` tie-break (B11).
- [ ] Is `issues.author_association` populated? Not checked.
- [ ] Secondary rate limits (B13).
- [ ] Per-page cost about 1 point from small samples. Re-measure, including re-observation.
- [x] Closed issues never appear in search data. **Resolved:** by-id re-observation captures them (23 so far).
- [ ] New: vanished issues, deleted or transferred? (B6)
- [ ] New: do reopened issues occur, and do we miss them? (B7)
- [ ] New: the MERGED PR on an open issue (B14).
- [ ] New: what is the earliest anchor date, so when do the first labels mature? (`min(observed_at)`)

## Known data biases
- Each crawl slice took the first 300 results in GitHub's default order, not a random sample. The daily discovery takes the first 500 of the **oldest** slice (B1).
- Event repos (e.g. `opencodeiiita/*`) with bursts of `/claim` comments are over-represented in early samples.
- Sample is only "good first issue"-labeled issues, so the GFI-label baseline is degenerate (replaced by `fewest_claims`).
- Per-repo cap (planned: 3) is enforced at training-set build time, not crawl time.
- We hold a few thousand issues out of about 69,000 created in the last 60 days.
- Re-observation only watches issues we already hold, so outcomes exist only for those.
- Many same-day snapshots; a naive row count overstates the data.
- Comment-derived features see only the newest 10 comments per issue.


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