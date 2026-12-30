# Decisions log

Each entry: decision, then why. Unverified claims are marked **(unverified)**. Add new decisions at the bottom of their section with the milestone tag.

Last updated: 2026-12-30 (mid-M3). Entries tagged (M3) were added in M3 chat 1, (M3b) in chat 2, (M3c) in chat 3, (M3d) in chat 4, (M3e) in chat 5, (M3f) in chat 6, (M3g) in chat 7.

## 1. Product and architecture
- **Rank by P(merged PR) = P(available) × P(merged) × P(solvable).** Each factor maps to one model, so the design follows from the math (M0).
- **Cheap-to-expensive funnel.** Rules and small ML models filter thousands of issues, and the LLM only sees ~20 per user. This keeps cost near zero (M0).
- **RAG only after an issue is picked.** Choosing is a recommendation problem (ML). Doing needs knowledge of one repo (RAG + LLM) (M0).
- **RAG ladder V0 to V6, measured by ablation:** basic, hybrid, reranker, similarity threshold, strict prompt, fallback routing, verifier. A wrong confident answer is worse than an honest "I don't know".
- **Agent loop is v2.** The fixed-branch router from RAG becomes the baseline the agent must beat.
- **LLM behind a provider interface** (Claude / Gemini / Ollama), because the Claude API has no free ongoing tier. ~80% of the project needs no LLM.
- **Web app is the main product, Telegram is the nudge.** A link is easier to demo than a bot.
- **Build order protects the demo:** models first (M0-M5), thin web app (M6), RAG (M7), extras (M8). If time runs out after M6, there is still a measured, deployed product.
- **Hybrid data sourcing (M3).** Live re-observation by id is the trusted point-in-time set for the ghost model (small, delayed, labels from mid-January 2027). GH Archive is used for the responsiveness model, where PR events (opened, merged, time to first review) are native and need no state reconstruction. Why: GH Archive stores events, not state, so assignee count, newest comments, bodies and labels at a past t need replay with gaps, which causes train/serve skew. This narrows the older "bulk history from GH Archive at M3" line in section 3 (M3).

## 2. Data model (Postgres)
- **Primary keys are GitHub's numeric `databaseId` as `BIGINT`,** plus the text `node_id` in a `UNIQUE` column for GraphQL lookups. IDs exceed 2.1 billion, so `INTEGER` overflows. The numeric ID also matches GH Archive for later joins. Global uniqueness across GitHub is **(unverified)**.
- **Never key on `repos.full_name`.** Repos get renamed and transferred, and names get reused. `full_name` is a plain mutable column, **not UNIQUE**, because a stale row and a new repo can briefly share a name.
- **`UNIQUE (repo_id, number)` on issues.** Issue numbers repeat across repos.
- **Foreign keys enforce ownership** (issue to repo, comment to issue). It forces insert order: repos, then issues, then comments, and deletes in reverse.
- **`CHECK (state IN ('OPEN','CLOSED'))`** and `NOT NULL` where a missing value would be a bug. `author_login` allows `NULL` (deleted accounts). `primary_language` allows `NULL`.
- **`TIMESTAMPTZ` everywhere.** GitHub gives UTC, and mixing zones causes subtle bugs.
- **Labels as `TEXT[]` for now.** We lose label colors, descriptions, and *when* a label was added. Label churn may need an events table later.
- **Current state plus history:** `repos` and `issues` hold the latest values (overwritten by upsert). `issue_snapshots` is append-only, keyed `(issue_id, observed_at)`, so history is never lost.
- **`linked_pr_count` is nullable.** `NULL` means "not checked", which differs from 0. It is **capped at 5** because the query asks `first: 5`, so crowded issues are undercounted.
- **Comments: store raw, first version only.** `ON CONFLICT DO NOTHING` means edits after a claim are not captured. We store only the **newest 10** per issue (`comments(last: 10)`), but `comment_count` holds the true total. Store raw bodies and author type, so noise rules can change later without recrawling.
- **`first_seen_at` / `last_seen_at`** record when *we* saw rows, independent of GitHub's dates.
- **`issue_pull_requests` table, key `(issue_id, pr_id)`.** One PR can close several issues, so `pr_id` alone would collide. Columns: `pr_number`, `state` (`OPEN`/`CLOSED`/`MERGED`), `merged`, `created_at`, `closed_at`, `merged_at`, `author_login`, `first_seen_at`, `last_seen_at`. Needed because counts alone cannot say whether a PR is new or was abandoned before t (M3).
- **`UPSERT_PR` never updates `created_at`, `author_login` or `first_seen_at`.** They are facts that must not move, and `first_seen_at` is our upper bound for "linked after t" (M3).
- **`issue_snapshots` gained `merged_pr_count` and `state_reason`** via `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`, because `CREATE TABLE IF NOT EXISTS` does not change an existing table. Snapshots from before M3 have `NULL` in both ("not recorded"). `linked_pr_count` may have changed meaning (older rows were written without closed PRs): **(unverified)**, so features should read `issue_pull_requests` (M3).
- **`state_reason` is diagnostic, not a label input.** Any close is already a ghost, so `state = CLOSED` is enough for the label (M3).
- **Same-day duplicate snapshots are kept.** The anchor builder picks one per issue per day instead of deleting data (M3).
- **`anchors` view (M3b).** One row per issue per UTC day: the **earliest** `OPEN` snapshot of that day (`DISTINCT ON (issue_id, UTC date)`). Earliest because a later same-day snapshot may already reflect events after the first; UTC because IST would split one UTC day in two. Old snapshots with `NULL` `merged_pr_count` still qualify (the label side reads `issue_pull_requests`). Earliest vs latest mattering in practice is **(unverified)**. First count: 21,104 snapshots gave 9,381 anchors.
- **`anchor_labels(w INTERVAL)` SQL function, not a view (M3b).** A view cannot take W. Returns `(issue_id, t, ghost)` with `ghost` 1, 0 or `NULL`. Only anchors with `t + w <= latest observation` appear (maturity rule). Semantics are in `docs/labeling_guide.md` section 7.
- **`issue_snapshots` gained `locked` and `is_archived` (M3c, B18),** with no default, so older rows stay `NULL` ("not recorded").
- **Postgres healthcheck (M3b).** `pg_isready` every 5 s, 12 retries, so `docker compose up -d --wait` waits for "ready", not just "started". Data lives in the named volume `pgdata` and survives container recreation (verified).
- **`issue_snapshots` gained `stargazer_count` and `pushed_at` (M3d, B20),** no default, so older rows stay `NULL`. A merge after t moves `pushed_at`, so today's value must never be used for an old anchor.
- **`issue_texts`, key `(issue_id, observed_at)` (M3d, B20).** `record_issue_text` adds a row only when title or body differs from the latest version (`IS NOT DISTINCT FROM`, so an empty body is not re-stored). Text already held was copied once from `issues`, because closed issues are never re-observed.
- **`anchor_features` view (M3d).** One row per anchor. Counts come from the anchor snapshot, not from `issues`. Abandoned PRs need `created_at <= t`, `closed_at <= t` and not merged.

## 3. Ingestion
- **GraphQL, not REST.** We name exactly the fields we need and cost fewer points.
- **Query with GraphQL variables** (`$q`, `$after`), never string edits.
- **Check the `errors` key in every response.** GraphQL returns HTTP 200 on failed queries.
- **Retry only transient failures** (network errors, 502/503/504) with exponential backoff (1s, 2s, 4s, 8s). Never retry a bad query.
- **Read rate limits from response headers** (`x-ratelimit-remaining`, `x-ratelimit-reset` as a Unix timestamp) and sleep until reset when low. Secondary (burst) limits are **not yet handled**.
- **Search is capped at 1000 results.** `issueCount` tells us if a slice is too big, so we split `created:START..END` recursively until each slice fits. Slices share a boundary second, and upserts absorb the duplicate.
- **Counting is nearly free** (~1 point for the whole count run). **A page of 25 issues costs ~1 point**, an estimate from small samples.
- **Generators (`yield`) not lists,** so each page is written as it arrives and memory stays small.
- **Commit after every page.** A crash loses at most one page (verified with Ctrl+C: 2 committed pages survived).
- **Idempotent upserts** (`ON CONFLICT (id) DO UPDATE`), so reruns are safe. One `observed_at` per crawl run marks a snapshot batch.
- **Postgres in Docker on host port 5433.** A local Windows Postgres owned 5432, so Python was silently talking to the wrong database. `docker compose exec` worked only because it runs inside the container.
- **Crawl a spread of ages,** not just recent issues. Ghosts are mostly old, so a model trained on fresh issues cannot learn staleness.
- **Don't block on 10k rows.** The pipeline works, and more data is one command away. Bulk history comes from GH Archive at M3.
- **Enforce the per-repo cap at training-set build time (SQL), not in the crawler.** It is a modeling choice we may change, and raw data lets us change it without recrawling.
- **Crawl query widened (M3).** `closedByPullRequestsReferences(first: 5, includeClosedPrs: true)` with `id databaseId number state merged createdAt closedAt mergedAt author { login }`, plus `stateReason`. Probe result: the argument exists (no GraphQL error) and the default already returned merged PRs (10 of 10). Whether the argument alone exposes closed-unmerged PRs is **(unverified)** in isolation, but 10 CLOSED-unmerged PR rows were captured after adding it.
- **Search-only crawl cannot see closes.** A closed issue drops out of `state:open` searches. So re-observation by id is required, and it already caught 23 closes in its first full run (M3).
- **Re-observation by id (M3).** `nodes(ids: $ids)` takes our `node_id` column (not `databaseId`), 50 per call (100 is the documented maximum, **(unverified)**). The field list is sliced out of `SEARCH` so both queries stay identical, and `store_issue` is reused unchanged. One `observed_at` per run, commit per batch. It watches only `issues.state = 'OPEN'`, because a closed issue's outcome is already recorded. Reopened issues are therefore not re-watched **(unverified how common)**.
- **Partial results for missing ids (M3).** `nodes(ids:)` returns `null` for a missing node plus a `NOT_FOUND` error, and the client raised on any `errors` key. Fix: `run_query(..., allow_not_found=False)`. With `True` it returns the data only if every error is `NOT_FOUND` and data exists; a mix with any other error still raises. Default off, because in a normal crawl a missing node is a bug that should fail loudly. `GitHubError` now carries `.errors`.
- **Daily job (M3).** `scripts/run_daily.py`: re-observe first (so closes are captured), then discover issues created in the last 3 days, cap 500. `scripts/daily.bat` starts the DB container and appends output to `logs/daily.log` (ignored by git). Registered as Windows task `firstpr_daily` at 20:00, with `-AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable`. Needs the laptop on, user logged in, Docker Desktop running. A missed day only thins anchors.
- **Silent-zero lesson.** A typo in `BASE_Q` (`"good first iissue"`) made discovery return 0 while the job reported success. Query constants live in one place and the daily job should fail loudly on a zero result when the window count is above zero (open item B3).
- **Cost not re-measured (M3).** Re-observation of 1,139 issues took about 23 calls and about 2 minutes. Point cost is **(unverified)**; secondary rate limits are still unhandled.
- **Discovery walks slices newest first with a per-slice cap (M3b, fixes B1).** `slice_queries(..., newest_first=True)` recurses into the newer half first; `crawl(..., per_slice=50, newest_first=True)` stops a slice after 50 stored issues, checked per page (25), so overshoot appears only when `per_slice` is not a multiple of 25. Verified: 10 slices x 50 = exactly 500 of an 8,555-issue window. Newest-first alone would only move the bias (the 3-day windows overlap, so we would re-fetch what we hold).
- **Known sampling bias (M3b, B19).** Even sampling per time slice, not per issue: a 390-issue slice is sampled at 12.8%, a 967-issue slice at 5.2%. `PER_SLICE=50` and `DISCOVER_CAP=500` are hard-coded; with more than 10 slices the oldest are skipped again. Planned fix: `per_slice = max(25, cap // slice_count)`, materializing `list(slice_queries(...))` first (count calls are nearly free).
- **`crawl` counts stored non-null nodes only (M3b, fixes B12).** Previously `len(nodes)` counted nulls.
- **One public `window_query(base_q, start, end)` and one `BASE_Q` constant in `crawler.py` (M3b, B3).** A leading underscore means module-private, and a second copy of the query string can drift (the `"iissue"` typo). `run_daily.py` and `slice_queries` both use it.
- **`check_discovery(window_count, discovered)` raises when the window has issues but nothing was discovered (M3b, B3).** The daily job fails loudly instead of printing "daily done".
- **Docker readiness (M3b, B16).** The 20:00 run on 12-21 failed with `Connection refused` on port 5433; cause never confirmed (Docker not up, or Postgres not ready yet). Fix: healthcheck, `docker compose up -d --wait`, and `daily.bat` first waits for the engine (`docker info`, 30 tries, `ping -n 11` pause because `timeout` can fail under Task Scheduler **(unverified)**), logs Docker output, and exits with a message if Docker never comes up. The retry loop has not been seen retrying **(unverified)**. The batch file does not start Docker Desktop; Docker Desktop is in the startup apps.
- **Task Scheduler triggers (M3b, B2).** `firstpr_daily` has a daily 20:00 trigger and an at-logon trigger with `PT5M` delay (verified). `StartWhenAvailable` true, `MultipleInstances` IgnoreNew, battery restrictions off (verified). Why both: `StartWhenAvailable` fires whenever the scheduler decides (it ran at 12:41 once); the logon trigger is predictable. `Last Result: 267009` means "running", not an error. `Set-ScheduledTask -Trigger` did not reset the settings (verified).
- **`BY_IDS` guard test (M3b, B8).** `test_by_ids_is_well_formed` checks balanced braces and parentheses and the key fields, so editing the tail of `SEARCH` cannot silently break the by-id query.

## 4. What the exploration taught us (drives features)
- **`assignees = 0` does not mean available.** Informal claims are common (e.g. shared task lists, "I'm working on it" comments).
- **Many `/claim` comments do not mean claimed by you.** In one repo four people typed `/claim` and one was assigned. "Number of claim comments" misleads. Assignment messages and assignee count are stronger.
- **Linked PRs: use `closedByPullRequestsReferences`, not `timelineItems`.** Probed on a known case: the field returned PR #22, the timeline had no PR event. Comment-text detection (PR URLs, `#123`) is a second source, to cross-check.
- **Timeline events** (`AssignedEvent`, `LabeledEvent`, `UnlabeledEvent`) carry timestamps, so partial history can be rebuilt. `timelineItems.totalCount` mixes comments and labels, so split by type.
- **Label churn** (repeated label/unlabel) suggests active triage. Candidate feature.
- **Some activity is automated and looks human.** Examples: duplicate "PR opened" comments 5 seconds apart, scheduled "Reviewed against the current rules" comments, command spam. Such comments bump `updatedAt`, which breaks naive recency. `author_type = Bot` covers 456 of 3,903 comments (M3e; an earlier 44-comment sample showed 0). Some automation also runs on `User` accounts. Features need **human-only recency**.
- **`authorAssociation` is relative to the repo.** `OWNER` / `MEMBER` / `COLLABORATOR` are maintainer-like. `CONTRIBUTOR` can occasionally be a hidden maintainer **(unverified)**, so also infer maintainers from behavior (who assigns, who replies to newcomers).
- **Repo-level features:** `author_is_repo_owner`, stars, repo cold start, GFI count and the fraction of a repo's open issues labeled GFI. A repo with 200 GFIs is likely mass-labeling or automated.
- **Difficulty features from the body:** length, number of file paths, number of checkboxes, test command present.
- **File paths in issue bodies** are free retrieval hints for the later RAG step.
- **Crowded issues:** several people asking within minutes with no maintainer reply means a newcomer is competing.
- **Closed-unmerged PRs exist in our data (M3).** `issue_pull_requests` holds CLOSED rows with `merged = false` (10 at first check), so `closed_unmerged_pr_count` is buildable.
- **A MERGED PR can be linked to a still-open issue (M3).** One case seen, not examined. It could be a feature or a hard rule.
- **Vanished issues (M3).** 3 stored issues return `NOT_FOUND`. Deleted or transferred is **(unverified)**. Counted, not labeled.
- **First outcomes (M3).** 23 closed issues: 16 closed with a merged PR, 5 `COMPLETED` with no merged PR, 2 `NOT_PLANNED`. They closed within days of our anchors and are not labels yet.
- **Volume check (M3).** Good-first-issue open issues created in the last 3, 14 and 60 days: 6,831, 27,231, 69,247. Our earlier guess of about 1.6 new issues per day was wrong; our database is a tiny slice.
- **`closedByPullRequestsReferences` misses PRs (M3f).** Checked by hand, 4 cases: a mention without a closing keyword is not linked (3), and `Closes #21 #23 #27 #29` linked only #21 (1). This qualifies "use it, not `timelineItems`" above: it is not complete.

## 5. Filtering (M2)
- **Hard-reject only certain cases:** not `OPEN`, repo archived, locked, or the **latest** snapshot shows an open linked PR. "Latest", not "ever seen", because PRs close.
- **Do not hard-reject on `assignee_count > 0`** (209 of 1,162, 18%) **or claim comments.** Stale assignees exist on years-old issues. These are features for the classifier to weigh.
- **`reject_reason` returns the first matching rule,** so counts depend on rule order (archived is checked before locked).
- **Result:** 972 of 1,162 pass. 174 rejected for open PRs, 14 archived, 2 locked (more locked issues are hidden behind the archived rule).
- **Baselines:** `random_pick`, `newest`, `fewest_claims` (fewest assignees, then fewest comments). A "GFI label" baseline was dropped because every row has the label. **Scoring baselines is deferred to M3**, since it needs outcome labels. `fewest_claims` needs a tie-breaker.
- **The `open_pr` rule is unchanged by `includeClosedPrs`.** It counts only PRs with `state = OPEN` in the latest snapshot (M3).
- **Hard rules per anchor (M3c).** The `anchors` view picks the earliest `OPEN` snapshot of the day, then drops it if `open_pr_count > 0`, `locked` or `is_archived`. `NULL` passes: a little noise in old anchors is better than using today's flags, which would leak the present. Filtering after picking drops the whole day. Effect: 18,061 to 15,344 anchors.
- **`open_pr_count` is usable on old snapshots (M3c).** Computed the same way since the first snapshot code (verified in git history). Risk, not observed: closed PRs can fill the `first: 5` slots and hide an open one.

## 6. Modeling principles (apply from M3 on)
- **Labels come from outcomes; features come from what was known at the time.** If a label rule uses a feature, the model rediscovers the rule (label leakage) and looks falsely brilliant.
- **Point-in-time rule per source (M3d, B20).** `author_association`: keep, it is never updated after first insert. Stars, `pushed_at`: snapshot, `NULL` before. Title, body: versioned; a feature reads the latest version with `observed_at <= t`, else the earliest (accepted leak for old anchors, size unverified). `primary_language`: leak accepted, rarely changes (unverified).
- **Time-based train/test splits only,** never random. Random splits leak the future.
- **Our crawl only sees open issues,** so it cannot observe outcomes by itself. We need re-observation by id and/or GH Archive.
- **Weak labels are noisy.** Hand-label a sample, write `docs/labeling_guide.md`, and report the noise honestly.
- **Beat baselines and ablate.** Report each component's contribution, not just the final number.
- **Treat issue and repo text as untrusted data** (prompt-injection risk) once an LLM reads it.
- **Ghost label (M3).** Anchor t = a snapshot that passes the hard rules. Horizon W = 30 days, a parameter (report 7/14/30). `ghost = 1` if within (t, t+W] any PR is linked or opened for the issue (open or merged), or the issue closes without a merged PR. `ghost = 0` if still open with no linked PR at t+W. Censored (no label) until t+W is observed. Full text in `docs/labeling_guide.md`.
- **Zombie handling (M3).** Open at t+W with no PR is a negative for the ghost model (still available). For the responsiveness model it is unlabeled, because that model learns from PR outcomes only. Slow is not dead.
- **Abandoned PR inside W still makes `ghost = 1`** for that anchor. A later anchor after the PR closed is a separate row, and `closed_unmerged_pr_count` is a feature there (M3).
- **"After t" for a PR means `created_at > t`.** A PR with `created_at <= t` and `closed_at <= t` is a pre-t abandoned PR (a feature). The exact link time is only bounded by `first_seen_at` **(unverified gap)** (M3).
- **Multiple anchors per issue, one per issue per day.** Splits are by time and an issue never spans train and test, otherwise neighboring anchors leak into each other (M3).
- **Maturity rule.** Label an anchor only when `t + W <= latest observation`, even if its event was seen earlier. Otherwise early positives bias the label rate upward (M3).
- **Vanished issues are not labeled** until we know if they were deleted or transferred (M3).
- **Re-observation is the only source of ghost outcomes** for issues we hold; GH Archive is reserved for the responsiveness model (see section 1) (M3).
- **Label function semantics (M3b, extended M3c).** A PR counts only if `issue_pull_requests.created_at` is in `(t, t+w]`. A close counts if `issues.closed_at` is in `(t, t+w]`, using `closed_at` and not snapshot times, because closed issues stop being observed after the close. `ghost = 0` if `closed_at > t + w` (proof it was open at t+w), or there is an `OPEN` snapshot at or after `t + w`. Otherwise `NULL`, so a vanished issue is not falsely negative. Before M3c the close-after-window case was `NULL`, which dropped real negatives.
- **7-day rate is at most the 30-day rate on the same anchors, but not comparable across anchor sets (M3b).** A longer window only adds events, yet the early-maturing 7d anchors are a different, earlier subset.
- **First dry run is a sanity check, not a result (M3b).** 7d: 214 mature, 213 labeled, rate 0.089, from the earliest days, with hard rules not applied. 14d and 30d: 0 mature. Anchors are uneven across days (114 on 12-16, 3,873 on 12-24, none on 12-19 and 12-22), so early labels are a small unrepresentative slice (about 2% of anchors).

- **Human comment = `author_type` not `Bot` (M3e).** It describes who produced the comment, so `/claim` counts. No repeated-text filter, because the most repeated text is a claim. Automation on `User` accounts is accepted noise, size unmeasured. `NULL` type is kept.
- **`days_since_human_comment` is `NULL` when there is none (M3e),** never 0. It uses `created_at <= t` only and sees only the newest 10 comments per observation.
- **`author_association` is the issue author's, kept as text (M3e),** because no order between the values has been shown. A comment author's association is the value at first fetch and is not used yet.
- **`author_is_repo_owner` skipped (M3e).** It disagrees with `author_association = 'OWNER'` on only 18 issues (cause unverified).
- **Body features (M3e):** `body_length`, `checkbox_count`, `file_path_count` (needs a `/` and a known extension, so `Node.js` does not count). Latest text with `observed_at <= t`, else the earliest.
- **Repo features (M3e):** `primary_language` from `repos` (accepted leak), `stars` and `days_since_push` from the anchor snapshot, `NULL` when not recorded.
- **Sanity set design (M3f).** W = 7 because no 30-day labels exist yet. One row per issue (earliest mature anchor), 25 per automatic class, max 2 per repo per class, ordered by `md5`, frozen in a table, labeled blind. The sheet is sorted by a salted hash so order does not reveal the class. Agreement is reported per class, then weighted, because the sample is forced 50/50.
- **Blind results are reported as blind (M3f).** 47/49. Both disagreements proved to be time zone errors by the labeler; the correction is listed separately and the CSV is unchanged.
- **Claimed-at-t issues are not hard-rejected (M3f).** 7 of 24 sampled `ghost = 0` rows looked claimed. Old assignments can be taken over, and `assignee_count` is already a feature. Documented as noise.
- **The PR coverage gap is not fixed yet (M3f).** Counting every mention would include passing references and partial work, and needs more API cost. Measure it on a sample before changing the label.
- **The split is built and tested at W = 7 first (M3g),** as a dry run, because no 30-day labels exist. W, cut, test end and cap are parameters of `split_rows`.
- **Gap of W between train and test (M3g).** Train: `t + w <= cut`. Test: `cut <= t < test_end`. All training labels are then known before the test period. First values: cut 2026-12-25, test end 2026-12-28 (UTC), chosen before any test label existed.
- **An issue eligible on both sides stays in train (M3g);** its test anchors are dropped. Dropping it from train would use the future to select rows. Cost: test holds only issues unseen in training.
- **Per-repo cap picks 3 issues per repo per side by `md5(issue_id || 'split-v1')` (M3g),** after the side is assigned, using no label or feature. All anchors of a kept issue on that side stay. The result is reproducible for the same data.
- **The cap ignores labels (M3g),** so immature test rows stay with `ghost = NULL`.
- **Read label rates only after a full re-observation (M3g, B27).** Positives can be proven from stored PRs and close dates; negatives need a later snapshot of that issue.
- **Baseline ties are broken by a salted md5 of the issue id (M3g, B11),** so load order does not matter.

## 7. Process
- **Typed by hand, small steps, predict then run, break on purpose.** Understanding over speed.
- **Git:** `.gitignore` before the first `git add`. Never commit `.env`, data, or models. Branch per milestone, tag `mN-done`, check `git status` and `git diff` before every commit.
- **Docs are the memory:** `PROJECT.md` (state) and `docs/decisions.md` (why) are updated at the end of every session and pasted or attached into every new chat.
- **pytest only collects `tests/` (M3).** `testpaths = ["tests"]` in `pyproject.toml`, because `scripts/test_store.py` and `tests/unit/test_store.py` clashed on basename. Rename the script (open item B9).
- **SQL logic is tested with SQL (M3c).** `tests/sql/*.sql` insert fake rows (negative ids, year 2000) inside a transaction, compare, and `ROLLBACK`. Run by hand; pytest does not collect them.
- **An SQL test must FAIL, not print nothing, when its rows are missing (M3d).** `test_anchor_labels.sql` returns 0 rows on an empty database (B21).
- **Shells on Windows (M3).** Git Bash for git, python, pytest, docker compose. cmd or PowerShell for `schtasks`, `Set-ScheduledTask` and `scripts\daily.bat`, since Git Bash rewrites `/SC`-style arguments.
- **Tests must run the real function (M3).** A lost `return` in `run_query` passed 11 tests because they patched around it; `test_github_client.py` caught it on its first run. When editing, show the full end state of the function so lines are not lost.
- **Wrong predictions are information, not failures (M3).** Examples: closed issues appeared where we predicted OPEN; `discovered` was 0 because of a typo; 500 not a few dozen.
- **Long-running jobs log unbuffered (M3g),** `python -u` in `daily.bat`, so a killed run shows where it stopped (B28).
- **Branch `m3-labels` is not merged and not tagged.** Merge to `main` and tag `m3-done` only when the M3 exit test passes (M3).
- **Answers to questions are given in the same turn as the question (M3b).** Hints and open questions come with a brief answer right away; do not leave them for the next turn.
- **`git --no-pager diff --staged` (M3b).** Plain `git diff` opens `less` and hangs the terminal until `q`.
- **Wrong predictions (M3b examples).** `discovered` was exactly 500, not 500 to 524 (50 is a multiple of the page size); 14d had 0 mature rows (earliest anchor 12-16, today 12-25).

## 8. Known limitations and biases
- First 300 results per slice in GitHub's default order, not a random sample.
- Event repos with `/claim` bursts are over-represented in early data.
- Only `good first issue`-labeled, open issues so far.
- ~1,162 issues is a small sample, so findings (e.g. old issues have more comments and assignees) are suggestive, not proven.
- Comment-derived features see only the newest 10 comments per issue.
- **Daily discovery took the oldest slice first (B1).** Fixed in M3b (see section 3).
- **Scheduled task (B2).** Confirmed in M3b. No failure alert exists.
- **Vanished and reopened issues (M3).** 3 vanished ids are re-requested every run; reopened issues are not re-watched.
- **`ISSUE_FIELDS` is sliced from `SEARCH` by string search (M3).** Editing the tail of `SEARCH` can break the by-id query silently.
- **Snapshot semantics changed in M3.** Old snapshots lack `merged_pr_count` and `state_reason`, and `linked_pr_count` may differ **(unverified)**.
- **Same-day duplicate snapshots** inflate row counts; use one anchor per issue per day.
- **Still a tiny sample.** Only good-first-issue open issues, a few thousand out of about 69,000 created in 60 days. Re-observation only watches issues we already hold.
- **Secondary rate limits unhandled; re-observation point cost unmeasured.**
- **`locked` and `is_archived` are `NULL` before 2026-12-26 (M3c),** so old anchors are not filtered on them.
- **B20 handled (M3d).** Remaining leaks: old-anchor title and body, `primary_language` (see section 6).
- **B19: discovery cap and per-slice size are hard-coded, sampling is per time slice (M3b).** See section 3.
- **Anchor days are uneven and have gaps (M3b).** 12-19 and 12-22 have no anchors (cause unverified, laptop off likely); 12-24 has 3,873 versus 114 on 12-16. Most anchors are recent and mature last.
- **Closes are concentrated in a few event repos (M3b).** Aframp 23, Soroban-Cookbook 16 and 15, sonic-3d-viewer 11, mirabase 9 of 250 closed. Makes the per-repo cap more important.
- **Docker wait loop in `daily.bat` not seen retrying (M3b).**
- **Unlabeled mature anchors (M3c):** issues never seen again stay `NULL`; 3 `pure_brew` rows seen at inspection (cause unverified).
- **NOT_FOUND ids grew from 3 to 42 (M3c, M3d),** cause unverified.
- **Body text leak exposure (M3e):** 15,344 of 19,217 anchors read text stored after t. Share actually changed is unverified.
- **Missing `stars` / push age tracks time (M3e),** a possible train/test mismatch (unverified).
- **PR coverage gap (M3f, B26).** Unlinked PRs are invisible to labels, the open-PR rule and PR features. Size unmeasured.
- **7d split is small on the train side (M3g):** two early days, 36 positives. Positive rates by day ranged from 1.8% to 17.4%, so train may not resemble test.
- **Daily runs have ended early with cause unverified (M3g, B28).**
