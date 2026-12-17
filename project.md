# FirstPR: project state

## One-line goal
Rank open GitHub issues by P(merged PR by this person), deliver top 3, help finish the PR.

## Core equation
P(merged) = P(available) x P(maintainers merge) x P(user can solve)

## Locked decisions
- Python, Postgres, LightGBM, PyTorch (stretch), sentence-transformers, Qdrant, FastAPI, Next.js
- Time-based train/test splits only
- LLM behind a provider interface (Claude / Gemini / Ollama)
- RAG ladder V0-V6, ablation-measured; agent loop is v2

1. Primary key: databaseId as a BIGINT, and also store the text id in a UNIQUE column. The numeric ID is compact and matches the IDs in GH Archive (our training data), so we can join the two later. The text ID is what GraphQL needs for lookups. We saw IDs above 2.1 billion, so it has to be BIGINT, not INTEGER. I believe these IDs are unique across all of GitHub, but verify that in the docs.
2. Duplicates: make the crawler idempotent with an upsert (INSERT ... ON CONFLICT (id) DO UPDATE). Running it twice gives the same result as once. For history, add a separate append-only snapshot table with an observed_at timestamp, so overwriting the current row never loses the past.

## Milestones
- [ ] M0 hello GitHub: Done

- [ ] M1 crawler + schema:

assignees: 0 does not mean available (informal claims are common)
Many /claim comments don't mean claimed by you
closedByPullRequestsReferences catches linked PRs, and the timeline misses them
Some comments look automated, which would break "recent activity" features (author type still unchecked)
Our samples were biased toward fresh issues, so the crawler needs varied queries
Store raw data, so we can change our minds about noise later

- [ ] M2 rules + baselines
- [ ] M3 labels + features
- [ ] M4 ghost classifier
- [ ] M5 ranker
- [ ] M6 API + web app + LLM top-3
- [ ] M7a RAG V0-V2
- [ ] M7b RAG V3-V6
- [ ] M8 board + Telegram
- [ ] M9 eval + demo

## Current status
\M0 done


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
