# Decisions log

Each entry: decision, then why. Unverified claims are marked **(unverified)**. Add new decisions at the bottom of their section with the milestone tag.

Last updated: 2026-12-21 (mid-M3). Entries tagged (M3) were added in the M3 chat.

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

## 4. What the exploration taught us (drives features)
- **`assignees = 0` does not mean available.** Informal claims are common (e.g. shared task lists, "I'm working on it" comments).
- **Many `/claim` comments do not mean claimed by you.** In one repo four people typed `/claim` and one was assigned. "Number of claim comments" misleads. Assignment messages and assignee count are stronger.
- **Linked PRs: use `closedByPullRequestsReferences`, not `timelineItems`.** Probed on a known case: the field returned PR #22, the timeline had no PR event. Comment-text detection (PR URLs, `#123`) is a second source, to cross-check.
- **Timeline events** (`AssignedEvent`, `LabeledEvent`, `UnlabeledEvent`) carry timestamps, so partial history can be rebuilt. `timelineItems.totalCount` mixes comments and labels, so split by type.
- **Label churn** (repeated label/unlabel) suggests active triage. Candidate feature.
- **Some activity is automated and looks human.** Examples: duplicate "PR opened" comments 5 seconds apart, scheduled "Reviewed against the current rules" comments, command spam. Such comments bump `updatedAt`, which breaks naive recency. `author_type = Bot` returned 0 rows, so automation under personal tokens shows as `User` **(hypothesis)**. Features need text patterns and **human-only recency**.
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

## 5. Filtering (M2)
- **Hard-reject only certain cases:** not `OPEN`, repo archived, locked, or the **latest** snapshot shows an open linked PR. "Latest", not "ever seen", because PRs close.
- **Do not hard-reject on `assignee_count > 0`** (209 of 1,162, 18%) **or claim comments.** Stale assignees exist on years-old issues. These are features for the classifier to weigh.
- **`reject_reason` returns the first matching rule,** so counts depend on rule order (archived is checked before locked).
- **Result:** 972 of 1,162 pass. 174 rejected for open PRs, 14 archived, 2 locked (more locked issues are hidden behind the archived rule).
- **Baselines:** `random_pick`, `newest`, `fewest_claims` (fewest assignees, then fewest comments). A "GFI label" baseline was dropped because every row has the label. **Scoring baselines is deferred to M3**, since it needs outcome labels. `fewest_claims` needs a tie-breaker.
- **The `open_pr` rule is unchanged by `includeClosedPrs`.** It counts only PRs with `state = OPEN` in the latest snapshot (M3).

## 6. Modeling principles (apply from M3 on)
- **Labels come from outcomes; features come from what was known at the time.** If a label rule uses a feature, the model rediscovers the rule (label leakage) and looks falsely brilliant.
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

## 7. Process
- **Typed by hand, small steps, predict then run, break on purpose.** Understanding over speed.
- **Git:** `.gitignore` before the first `git add`. Never commit `.env`, data, or models. Branch per milestone, tag `mN-done`, check `git status` and `git diff` before every commit.
- **Docs are the memory:** `PROJECT.md` (state) and `docs/decisions.md` (why) are updated at the end of every session and pasted or attached into every new chat.
- **pytest only collects `tests/` (M3).** `testpaths = ["tests"]` in `pyproject.toml`, because `scripts/test_store.py` and `tests/unit/test_store.py` clashed on basename. Rename the script (open item B9).
- **Shells on Windows (M3).** Git Bash for git, python, pytest, docker compose. cmd or PowerShell for `schtasks`, `Set-ScheduledTask` and `scripts\daily.bat`, since Git Bash rewrites `/SC`-style arguments.
- **Tests must run the real function (M3).** A lost `return` in `run_query` passed 11 tests because they patched around it; `test_github_client.py` caught it on its first run. When editing, show the full end state of the function so lines are not lost.
- **Wrong predictions are information, not failures (M3).** Examples: closed issues appeared where we predicted OPEN; `discovered` was 0 because of a typo; 500 not a few dozen.
- **Branch `m3-labels` is not merged and not tagged.** Merge to `main` and tag `m3-done` only when the M3 exit test passes (M3).

## 8. Known limitations and biases
- First 300 results per slice in GitHub's default order, not a random sample.
- Event repos with `/claim` bursts are over-represented in early data.
- Only `good first issue`-labeled, open issues so far.
- ~1,162 issues is a small sample, so findings (e.g. old issues have more comments and assignees) are suggestive, not proven.
- Comment-derived features see only the newest 10 comments per issue.
- **Daily discovery takes the oldest slice first (M3, bug B1).** The cap of 500 hit inside the oldest slice of a 6,831-issue window, so the newest issues are never reached.
- **Scheduled task unconfirmed (M3, bug B2).** Not yet seen writing its own block in `logs/daily.log`. No failure alert exists.
- **Vanished and reopened issues (M3).** 3 vanished ids are re-requested every run; reopened issues are not re-watched.
- **`ISSUE_FIELDS` is sliced from `SEARCH` by string search (M3).** Editing the tail of `SEARCH` can break the by-id query silently.
- **Snapshot semantics changed in M3.** Old snapshots lack `merged_pr_count` and `state_reason`, and `linked_pr_count` may differ **(unverified)**.
- **Same-day duplicate snapshots** inflate row counts; use one anchor per issue per day.
- **Still a tiny sample.** Only good-first-issue open issues, a few thousand out of about 69,000 created in 60 days. Re-observation only watches issues we already hold.
- **Secondary rate limits unhandled; re-observation point cost unmeasured.**
