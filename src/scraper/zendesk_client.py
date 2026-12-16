"""Fetch all published help-center articles from the public Zendesk Help Center API."""

import logging
import time
from collections.abc import Iterator

import httpx

log = logging.getLogger(__name__)

RETRY_STATUSES = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 4


def _get_with_retry(client: httpx.Client, url: str) -> httpx.Response:
    """GET with exponential backoff on transient errors (429/5xx and network errors)."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = client.get(url)
            if resp.status_code not in RETRY_STATUSES:
                resp.raise_for_status()
                return resp
            wait = float(resp.headers.get("Retry-After", 2 ** attempt))
            log.warning("zendesk transient status", extra={"data": {"status": resp.status_code, "attempt": attempt}})
        except httpx.TransportError as exc:
            if attempt == MAX_ATTEMPTS:
                raise
            wait = 2 ** attempt
            log.warning("zendesk network error", extra={"data": {"error": str(exc), "attempt": attempt}})
        if attempt == MAX_ATTEMPTS:
            resp.raise_for_status()
        time.sleep(wait)
    raise RuntimeError("unreachable")


def iter_articles(base_url: str, locale: str, per_page: int = 100) -> Iterator[dict]:
    """Yield raw article dicts across all pages, skipping drafts."""
    url = f"{base_url}/api/v2/help_center/{locale}/articles.json?per_page={per_page}"
    with httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": "kb-sync/1.0"}) as client:
        while url:
            data = _get_with_retry(client, url).json()
            for article in data.get("articles", []):
                if not article.get("draft"):
                    yield article
            url = data.get("next_page")
            log.info("zendesk page fetched", extra={"data": {"next": bool(url)}})
