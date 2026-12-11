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

## Milestones
- [ ] M0 hello GitHub
- [ ] M1 crawler + schema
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
(none yet)