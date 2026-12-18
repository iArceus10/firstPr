# FirstPR: project state

## One-line goal
Rank open GitHub issues by P(merged PR by this person), deliver top 3, help finish the PR.

## Core equation
P(merged) = P(available) x P(maintainers merge) x P(user can solve)

----

> Read this first, then `docs/decisions.md` (the "why"), then `src/firstpr/db/schema.sql`.
> Last updated: end of M2.

## Goal
Rank open GitHub issues by P(this person gets a merged PR), deliver the top 3, then help finish the PR.

**Core equation:** P(merged) = P(available) × P(maintainers respond and merge) × P(this person can solve it)

| Factor | Component |
|---|---|
| Available? | Ghost classifier (LightGBM) |
| Merged? | Repo responsiveness model (LightGBM) |
| Solvable? | Difficulty model + two-tower (stretch) |

Funnel: crawl → hard rules → features → ML scoring → rank → LLM explains top 3 → web app / Telegram. RAG (repo brief) happens only *after* the user picks an issue. Agent loop is v2.

## How we work (protocol)
- The learner types every line. Never dump whole files: small chunks only.
- Every code block gives: exact file path, one-line purpose, exact terminal commands, then next steps.
- Hints come with open questions. Answers stay brief. No repeated explanations.
- One working step = one commit. One branch per milestone (`mN-name`), merge to `main` when the exit test passes, tag `mN-done`.
- Run, predict, break on purpose, then commit. Paste real errors, not descriptions.
- Flag anything unverified as unverified.

## Stack
Python 3.11, Postgres 16 (Docker, **host port 5433**), httpx, psycopg3, pytest, LightGBM, PyTorch (stretch), sentence-transformers, Qdrant, FastAPI, Next.js, LLM behind a provider interface (Claude / Gemini / Ollama). Claude API is not free, so the LLM layer stays swappable.

## Milestones
- [x] M0 hello GitHub (`m0-done`)
- [x] M1 crawler + schema (`m1-done`)
- [x] M2 rules + baselines (`m2-done`; 7 tests pass)
- [ ] **M3 labels + features** (next)
- [ ] M4 ghost classifier
- [ ] M5 ranker
- [ ] M6 API + web app + LLM top-3
- [ ] M7a RAG V0-V2 (basic, hybrid, reranker)
- [ ] M7b RAG V3-V6 (threshold, strict prompt, fallback routing, verifier)
- [ ] M8 pipeline board + Telegram
- [ ] M9 eval, polish, demo

## Current state
**Data (Postgres):** 1,162 issues, 603 repos, 1,152 comments, 1,674 snapshots, created over ~2 years. All came from `label:"good first issue" is:issue state:open` searches. Older issues (>90 days) average 2.5 comments and 22% have assignees; newer ones 0.4 and 11%.

**Tables:** `repos`, `issues`, `comments`, `issue_snapshots` (see `schema.sql`).

**Code that works:**
- `ingestion/github_client.py`: GraphQL client, retries with backoff, sleeps when rate limit is low
- `ingestion/crawler.py`: search, pagination, date-slicing past the 1000-result cap
- `ingestion/store.py`: upserts repos, issues, last 10 comments, and a snapshot per issue
- `ingestion/run.py`: crawl loop, commits per page
- `filtering/rules.py` + `load.py`: hard rejects on the latest snapshot (972 of 1,162 pass)
- `models/baselines.py`: `random_pick`, `newest`, `fewest_claims`
- `tests/unit/test_rules.py`: 7 tests

**Repo layout (actual):**
```
firstpr/
  PROJECT.md  README.md  docker-compose.yml  pyproject.toml  .env  .env.example  .gitignore
  docs/decisions.md
  scripts/   run_crawl.py apply_rules.py show_baselines.py + exploration/test scripts
  src/firstpr/
    db/          schema.sql session.py
    ingestion/   github_client.py crawler.py store.py run.py
    filtering/   rules.py load.py
    models/      baselines.py
  tests/unit/    test_rules.py
```

## Everyday commands
```bash
docker compose up -d                                          # start Postgres
docker compose exec db psql -U firstpr -d firstpr -c "SQL"    # query the DB
docker compose exec -T db psql -U firstpr -d firstpr < src/firstpr/db/schema.sql   # apply schema
python scripts/run_crawl.py       # crawl more (edit dates/caps in the script)
python scripts/apply_rules.py     # rejection counts
pytest -q
```
Python scripts connect via `DATABASE_URL` in `.env` (port 5433).

## Next: M3 (labels + features)
Plan, in order:
1. Write `docs/labeling_guide.md`: exact definitions of "ghost" and "good outcome", **using only outcomes, never the features** (avoid label leakage).
2. Hand-label ~50 issues as available / not available / unsure as a sanity set.
3. Build an outcome source: our crawl only sees *open* issues, so it can't observe closures. Options: recrawl known issues **by id** over time, and/or load GH Archive history.
4. Feature builder: issue, repo, comment-pattern features (see decisions.md).
5. Time-based splits and a per-repo cap (SQL), no random splits.
6. Score the three baselines against labels. This was deferred from M2.

**Starting question for M3:** what concrete, observable outcome defines a ghost without referencing any feature we'll feed the model?

## Open questions and unverified claims
- [ ] Are `databaseId`s unique across all of GitHub (issues, comments)? Verify in docs. We assumed yes.
- [ ] What exactly does `closedByPullRequestsReferences` cover (closing keywords, sidebar links, both)? Check docs. We cap it at 5 PRs per issue.
- [ ] March crawl: 190 fetched, 189 stored. Probably a `null` search node skipped. Unverified.
- [ ] Do all 14 archived-repo issues also appear locked? (16 locked, only 2 counted because archived is checked first.) Check with SQL.
- [ ] `author_type = Bot` returned 0 rows (44 comments). Automation under personal tokens probably shows as `User`. Need text-pattern features.
- [ ] Is `CONTRIBUTOR` sometimes a hidden maintainer (private org members)? Hypothesis only.
- [ ] `fewest_claims` has no tie-breaker, and `newest` and `fewest_claims` returned identical top 3 (probably many 0/0 ties resolved by load order). Add a deterministic tie-break before scoring baselines.
- [ ] `issues.author_association` is stored but we haven't checked it's populated.
- [ ] GitHub secondary rate limits (burst protection) are not handled yet.
- [ ] Per-page cost estimated at about 1 point from small samples. Re-measure on bigger crawls.
- [ ] `closed` issues never appear in our data (state:open searches). Needed for outcome labels.

## Known data biases
- Each crawl slice took the first 300 results in GitHub's default order, not a random sample.
- Event repos (e.g. `opencodeiiita/*`) with bursts of `/claim` comments are over-represented in early samples.
- Sample is only "good first issue"-labeled issues, so the GFI-label baseline is degenerate (replaced by `fewest_claims`).
- Per-repo cap (planned: 3) is enforced at training-set build time, not crawl time.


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