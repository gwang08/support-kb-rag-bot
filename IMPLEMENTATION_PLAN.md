# Implementation Plan — Support KB RAG Bot

Source of truth: `OptiSigns_-_Fullstack_Intern_Take-Home_Test.pdf` (70 pts pass, +5 bonus).

## Scoring map

| Area | Pts | Status |
|---|---|---|
| Scrape & clean quality | 25 | Done: 399/399 articles, Markdown with links, code blocks, URLs |
| API-based vector-store upload | 20 | Done: 399 docs indexed via Gemini File Search API, 0 failures |
| Daily job deployment & logs | 15 | Done: Docker image, `docker run` exit 0; VPS scheduler under PM2 |
| Code clarity + README | 10 | Done: README one page, 12 offline tests |
| Bonus tests | +5 | 12 offline unit tests pass |

## Phases

| # | Phase | Status | Evidence |
|---|---|---|---|
| 0 | Read PDF, review prompt | Done | Scope notes in chat |
| 1 | Scrape → Markdown | Done | 399 articles, one file each under `data/articles/` |
| 2 | Gemini File Search upload | Done | Store `supportkb-rjcgjqna0cr6`: 399 active docs, 2.28 MB |
| 3 | Daily sync (`main.py`) | Done | Full run: added 399, failed 0. Re-run: skipped 399, exit 0 |
| 4 | Docker | Done | Built locally and on VPS; success exit 0; invalid key exit 1 |
| 5 | PM2 + VPS | Done | `support-kb-scheduler` online; next run 2026-12-17 02:00 UTC; scheduler cycle tested |
| 6 | Assistant test + screenshot | Done | `samples/screenshot-assistant.png` (API render) |
| 7 | GitHub | Pending | Repo not created; no push |

## Known issues and decisions

- **Model-invented citation:** the assistant once wrote an `Article URL:` for an article not in the corpus. Fixed: citations come only from retrieved chunk metadata (`src/assistant/ask.py`).
- **AI Studio capture:** not done. Requires a logged-in Google session. The image is an API render.
- **Chunk counts:** not exposed by the API. Only store-level counts are logged.
- **Update strategy:** the API has no replace call. Update = delete old document, then upload.
- **Model:** `gemini-2.5-flash`, set in `.env` as `GEMINI_MODEL`.

## Open items for the user

- Revoke and rotate the Gemini key. It was pasted in chat; the local `.env` and the VPS `.env` both hold it.
- Create the GitHub repo `support-kb-rag-bot` and approve the push.
- Take the AI Studio screenshot if the grader requires one from AI Studio itself.
