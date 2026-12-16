# Support KB RAG Bot

Scrapes the public OptiSigns help center, syncs it to a Gemini File Search store once a day, and answers questions as "OptiBot" with cited article URLs.

## Architecture

```
Zendesk Help Center API ──► scrape (httpx, retries, pagination)
        │                       │ html → clean Markdown (BeautifulSoup + markdownify)
        │                       ▼
        │                 data/articles/<id>-<slug>.md   (header: Article URL, Last updated)
        │                       │ sha256 per article
        ▼                       ▼
 data/state.json ◄── diff (add / update / skip / remove) ──► Gemini File Search store
 (article id → doc, hash)                                    (upload, poll, delete)
                                                              │
 ask.py (OptiBot system prompt, file_search tool) ◄───────────┘
```

- `main.py` is the one-shot job. Exit 0 on success, 1 when the run cannot proceed.
- `scheduler/daily_scheduler.py` runs the Docker job once a day. PM2 supervises the scheduler, not the job.

## Local setup

```bash
cp .env.sample .env          # then set GEMINI_API_KEY (never commit .env)
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m pytest             # offline unit tests
python main.py               # scrape + sync once
python -m src.assistant.ask "How do I add a YouTube video?"
```

## Docker

```bash
docker build -t support-kb-rag-bot .
docker run --rm --env-file .env -v "$PWD/data:/app/data" support-kb-rag-bot
echo $?   # 0 on success, 1 on failure
```

Compose is not used; a single container is enough.

## Gemini File Search integration

- Store: created once with `file_search_stores.create`, reused by name from `state.json`.
- Upload: `file_search_stores.upload_to_file_search_store` with `text/markdown`, display name = article title, custom metadata `article_id` and `url`.
- Indexing: the upload returns a long-running operation; we poll `operations.get` until `done`, then store the `document_name`.
- Query: `models.generate_content` with `Tool(file_search=FileSearch(file_search_store_names=[...]))` and the system prompt from the assignment, verbatim.
- Sources: returned from `grounding_metadata.grounding_chunks[].retrieved_context`.

## Chunking strategy

Gemini File Search chunks and embeds documents itself. We do not set `chunking_config`, so the API defaults apply. The API does not expose per-document chunk counts, so the run log reports store-level counts only (`active_documents`, `pending_documents`, `failed_documents`, `size_bytes`). We do not claim manual embedding statistics.

## Daily synchronization

Each run: scrape → hash each article → plan (add / update / skip / remove) → apply → save state after every item.

- **Add:** new article, or previous upload failed.
- **Update:** content hash changed. The old document is deleted, then the new one uploaded.
- **Skip:** same hash and already indexed.
- **Remove:** article gone upstream. Its document is deleted.
- **Safety:** the run aborts if fewer than `MIN_ARTICLES` (30) are scraped, so a broken scrape cannot wipe the store.
- **Failures:** a failed upload is recorded and retried on the next run; the run still exits 0.

Run log (one JSON line, final entry): `total, added, updated, skipped, failed, removed, failures, store_stats, duration_s`.

## VPS deployment (DigitalOcean)

Status: **deployed** at `/opt/support-kb-rag-bot` (VPS 2 vCPU, 3.8 GB RAM, UTC).

1. Docker installed with `apt-get install docker.io` (only new package). Existing PM2 apps and Caddy were not touched.
2. Project copied to `/opt/support-kb-rag-bot`; `.env` chmod 600; `data/` owned by uid 1000 (container user).
3. Image built on the VPS; a `docker run` cycle exited 0 and skipped all 399 unchanged articles.
4. `pm2 start ecosystem.config.js --only support-kb-scheduler`, then `pm2 save`. Pre-change PM2 dump backed up to `/root/.pm2/dump.pm2.bak-20261216`. `pm2-root` systemd unit was already enabled, so reboot survival is in place.
5. Daily run: 02:00 UTC (= 09:00 Asia/Saigon). Change with `SCHEDULE_HOUR` in `ecosystem.config.js`.
6. Existing apps (alpha-trader, alpha-swing-bot, vortexbot, gmgn-wallet-bot, web apps, thu-chi-bot) and Caddy were not modified or restarted.

## PM2 logs and monitoring

```bash
pm2 status                          # scheduler state and restarts
pm2 logs support-kb-scheduler       # live scheduler output
pm2 monit                           # CPU / memory
tail -n 5 logs/runs.jsonl           # one line per daily job: status, exit code, timestamps
```

PM2 log files: `logs/scheduler.out-10.log`, `logs/scheduler.err-10.log` (on the VPS). Live logs stay on the VPS. Sample logs committed at `samples/run-logs/`:
- `sync-first-full-run.log`: first full sync, 399 added, 0 failed.
- `docker-run-incremental.log`: `docker run` re-run, 399 skipped, exit 0.

## Assistant screenshot

Test prompt "How do I add a YouTube video?" answered by the API with a verified `Article URL:` citation. Run `python test_bot.py` (checks: non-empty, at most 5 bullets, 1-3 cited URLs, all cited URLs retrieved from the store). Output: `samples/test-bot-run.txt`. Screenshot (command + output): `samples/screenshot-api-test.png`. Earlier render of the same answer: `samples/screenshot-assistant.png`.

Limitation: the AI Studio web UI available to the test account has no File Search control (checked: Run settings, Outils, the + menu, Advanced settings). The store cannot be attached to an AI Studio prompt from the UI, so the AI Studio step could not be run. The same store and the same system prompt are exercised through the API instead.

Citation guard: the model can invent URLs (observed once, `360050965314`, which is not in the corpus). `src/assistant/ask.py` therefore drops model-written `Article URL:` lines and writes only URLs from retrieved chunks' metadata, max 3.
