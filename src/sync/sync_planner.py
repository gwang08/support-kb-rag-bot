"""Pure diff logic: decide what to add, update, skip, remove for one sync run.

No network or file I/O here, so it is cheap to unit test.
"""

from dataclasses import dataclass, field

from src.sync.state_store import DocRecord


@dataclass
class ScrapedItem:
    article_id: str
    title: str
    url: str
    content_hash: str
    path: str


@dataclass
class SyncPlan:
    add: list[ScrapedItem] = field(default_factory=list)  # new, or previously failed
    update: list[ScrapedItem] = field(default_factory=list)  # content changed
    skip: list[ScrapedItem] = field(default_factory=list)  # unchanged and indexed
    remove: list[tuple[str, DocRecord]] = field(default_factory=list)  # gone upstream


def build_plan(scraped: list[ScrapedItem], known: dict[str, DocRecord]) -> SyncPlan:
    plan = SyncPlan()
    seen: set[str] = set()
    for item in scraped:
        seen.add(item.article_id)
        record = known.get(item.article_id)
        if record is None:
            plan.add.append(item)
        elif record.status != "indexed":
            plan.add.append(item)  # previous upload failed: retry as a fresh add
        elif record.content_hash != item.content_hash:
            plan.update.append(item)
        else:
            plan.skip.append(item)
    for article_id, record in known.items():
        if article_id not in seen:
            plan.remove.append((article_id, record))
    return plan
