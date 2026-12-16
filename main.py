"""One-shot daily job: scrape -> hash -> diff -> sync to Gemini File Search -> stats.

Exit 0 on success (even with per-article upload failures, which are retried next run).
Exit 1 when the run cannot proceed (missing key, scrape below MIN_ARTICLES, store error).
"""

import logging
import sys
from datetime import datetime, timezone

from src.config import load_settings
from src.logging_setup import setup_logging
from src.scraper.scrape_articles import scrape_all
from src.sync import file_search_store as fss
from src.sync.state_store import load_state, save_state
from src.sync.sync_runner import run_sync, to_scraped_items

log = logging.getLogger("main")


def main() -> int:
    setup_logging()
    started = datetime.now(timezone.utc)
    log.info("run started", extra={"data": {"started": started.isoformat(timespec="seconds")}})
    try:
        settings = load_settings()
        scraped = scrape_all(settings)
        state = load_state(settings.state_path)
        client = fss.get_client(settings.gemini_api_key)
        store_name = fss.ensure_store(client, settings.store_display_name, state.store_name)
        stats = run_sync(
            client, settings.state_path, state, store_name, to_scraped_items(scraped), settings.articles_dir
        )
        save_state(settings.state_path, state)
        summary = {
            **stats.as_dict(),
            "store": store_name,
            "store_stats": fss.store_stats(client, store_name),
            "duration_s": round((datetime.now(timezone.utc) - started).total_seconds(), 1),
        }
        log.info("run finished", extra={"data": summary})
        return 0
    except Exception:
        log.exception("run failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
