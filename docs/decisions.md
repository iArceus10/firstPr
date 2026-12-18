# Decisions log

Each entry: decision, then why. Unverified claims are marked **(unverified)**. Add new decisions at the bottom of their section with the milestone tag.

## 1. Product and architecture
- **Rank by P(merged PR) = P(available) × P(merged) × P(solvable).** Each factor maps to one model, so the design follows from the math (M0).
- **Cheap-to-expensive funnel.** Rules and small ML models filter thousands of issues, and the LLM only sees ~20 per user. This keeps cost near zero (M0).
- **RAG only after an issue is picked.** Choosing is a recommendation problem (ML). Doing needs knowledge of one repo (RAG + LLM) (M0).
- **RAG ladder V0 to V6, measured by ablation:** basic, hybrid, reranker, similarity threshold, strict prompt, fallback routing, verifier. A wrong confident answer is worse than an honest "I don't know".
- **Agent loop is v2.** The fixed-branch router from RAG becomes the baseline the agent must beat.
- **LLM behind a provider interface** (Claude / Gemini / Ollama), because the Claude API has no free ongoing tier. ~80% of the project needs no LLM.
- **Web app is the main product, Telegram is the nudge.** A link is easier to demo than a bot.
- **Build order protects the demo:** models first (M0-M5), thin web app (M6), RAG (M7), extras (M8). If time runs out after M6, there is still a measured, deployed product.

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

## 5. Filtering (M2)
- **Hard-reject only certain cases:** not `OPEN`, repo archived, locked, or the **latest** snapshot shows an open linked PR. "Latest", not "ever seen", because PRs close.
- **Do not hard-reject on `assignee_count > 0`** (209 of 1,162, 18%) **or claim comments.** Stale assignees exist on years-old issues. These are features for the classifier to weigh.
- **`reject_reason` returns the first matching rule,** so counts depend on rule order (archived is checked before locked).
- **Result:** 972 of 1,162 pass. 174 rejected for open PRs, 14 archived, 2 locked (more locked issues are hidden behind the archived rule).
- **Baselines:** `random_pick`, `newest`, `fewest_claims` (fewest assignees, then fewest comments). A "GFI label" baseline was dropped because every row has the label. **Scoring baselines is deferred to M3**, since it needs outcome labels. `fewest_claims` needs a tie-breaker.

## 6. Modeling principles (apply from M3 on)
- **Labels come from outcomes; features come from what was known at the time.** If a label rule uses a feature, the model rediscovers the rule (label leakage) and looks falsely brilliant.
- **Time-based train/test splits only,** never random. Random splits leak the future.
- **Our crawl only sees open issues,** so it cannot observe outcomes by itself. We need re-observation by id and/or GH Archive.
- **Weak labels are noisy.** Hand-label a sample, write `docs/labeling_guide.md`, and report the noise honestly.
- **Beat baselines and ablate.** Report each component's contribution, not just the final number.
- **Treat issue and repo text as untrusted data** (prompt-injection risk) once an LLM reads it.

## 7. Process
- **Typed by hand, small steps, predict then run, break on purpose.** Understanding over speed.
- **Git:** `.gitignore` before the first `git add`. Never commit `.env`, data, or models. Branch per milestone, tag `mN-done`, check `git status` and `git diff` before every commit.
- **Docs are the memory:** `PROJECT.md` (state) and `docs/decisions.md` (why) are updated at the end of every session and pasted or attached into every new chat.

## 8. Known limitations and biases
- First 300 results per slice in GitHub's default order, not a random sample.
- Event repos with `/claim` bursts are over-represented in early data.
- Only `good first issue`-labeled, open issues so far.
- ~1,162 issues is a small sample, so findings (e.g. old issues have more comments and assignees) are suggestive, not proven.
- Comment-derived features see only the newest 10 comments per issue.
