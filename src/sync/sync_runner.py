"""Apply a sync plan to Gemini File Search and persist the manifest.

Order per item: delete old document (if updating), upload new, record state.
A failed item is recorded as "failed" and retried on the next run; the run continues.
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path

from google import genai

from src.sync import file_search_store as fss
from src.sync.state_store import DocRecord, State, save_state
from src.sync.sync_planner import ScrapedItem, SyncPlan, build_plan

log = logging.getLogger(__name__)


@dataclass
class SyncStats:
    total: int = 0
    added: int = 0
    updated: int = 0
    skipped: int = 0
    failed: int = 0
    removed: int = 0
    failures: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "total": self.total,
            "added": self.added,
            "updated": self.updated,
            "skipped": self.skipped,
            "failed": self.failed,
            "removed": self.removed,
            "failures": self.failures,
        }


def run_sync(
    client: genai.Client,
    state_path: Path,
    state: State,
    store_name: str,
    scraped: list[ScrapedItem],
    articles_dir: Path,
) -> SyncStats:
    state.store_name = store_name
    plan: SyncPlan = build_plan(scraped, state.articles)
    stats = SyncStats(total=len(scraped), skipped=len(plan.skip))

    for article_id, record in plan.remove:
        _remove(client, state, article_id, record, stats)
        save_state(state_path, state)

    for item in plan.update:
        _delete_existing(client, state, item.article_id, stats)
        _upsert(client, state, store_name, item, articles_dir, stats, kind="updated")
        save_state(state_path, state)

    for item in plan.add:
        _upsert(client, state, store_name, item, articles_dir, stats, kind="added")
        save_state(state_path, state)

    stats.skipped = len(plan.skip)
    return stats


def _delete_existing(client: genai.Client, state: State, article_id: str, stats: SyncStats) -> None:
    """Remove the old document before uploading its replacement, so no stale copy stays."""
    record = state.articles.get(article_id)
    if record and record.doc_name:
        try:
            fss.delete_document(client, record.doc_name)
        except Exception as exc:  # already gone upstream is fine; anything else is logged
            log.warning("delete old doc failed", extra={"data": {"doc": record.doc_name, "error": str(exc)}})


def _upsert(
    client: genai.Client,
    state: State,
    store_name: str,
    item: ScrapedItem,
    articles_dir: Path,
    stats: SyncStats,
    kind: str,
) -> None:
    try:
        doc_name = fss.upload_document(
            client,
            store_name,
            Path(item.path),
            display_name=item.title[:500],
            metadata={"article_id": item.article_id, "url": item.url},
        )
        state.articles[item.article_id] = DocRecord(
            content_hash=item.content_hash,
            title=item.title,
            url=item.url,
            status="indexed",
            doc_name=doc_name,
        )
        setattr(stats, kind, getattr(stats, kind) + 1)
        log.info("indexed", extra={"data": {"kind": kind, "article_id": item.article_id, "doc": doc_name}})
    except Exception as exc:
        state.articles[item.article_id] = DocRecord(
            content_hash=item.content_hash,
            title=item.title,
            url=item.url,
            status="failed",
            error=str(exc)[:500],
        )
        stats.failed += 1
        stats.failures.append({"article_id": item.article_id, "error": str(exc)[:200]})
        log.error("upload failed", extra={"data": {"article_id": item.article_id, "error": str(exc)[:200]}})


def _remove(client: genai.Client, state: State, article_id: str, record: DocRecord, stats: SyncStats) -> None:
    if record.doc_name:
        try:
            fss.delete_document(client, record.doc_name)
        except Exception as exc:
            log.warning("delete removed doc failed", extra={"data": {"doc": record.doc_name, "error": str(exc)}})
            return  # keep the record so the next run retries the deletion
    state.articles.pop(article_id, None)
    stats.removed += 1
    log.info("removed obsolete", extra={"data": {"article_id": article_id}})


def to_scraped_items(scraped) -> list[ScrapedItem]:
    return [
        ScrapedItem(
            article_id=a.article_id,
            title=a.title,
            url=a.url,
            content_hash=a.content_hash,
            path=str(a.path),
        )
        for a in scraped
    ]
