from src.sync.state_store import DocRecord
from src.sync.sync_planner import ScrapedItem, build_plan


def item(article_id: str, content_hash: str) -> ScrapedItem:
    return ScrapedItem(article_id=article_id, title=f"A{article_id}", url="u", content_hash=content_hash, path="p")


def indexed(content_hash: str) -> DocRecord:
    return DocRecord(content_hash=content_hash, title="t", url="u", status="indexed", doc_name="d")


def test_new_article_is_added():
    plan = build_plan([item("1", "h1")], {})
    assert [i.article_id for i in plan.add] == ["1"]


def test_unchanged_article_is_skipped():
    plan = build_plan([item("1", "h1")], {"1": indexed("h1")})
    assert [i.article_id for i in plan.skip] == ["1"]
    assert plan.add == [] and plan.update == []


def test_changed_hash_is_updated():
    plan = build_plan([item("1", "h2")], {"1": indexed("h1")})
    assert [i.article_id for i in plan.update] == ["1"]


def test_failed_previous_upload_is_retried_as_add():
    failed = DocRecord(content_hash="h1", title="t", url="u", status="failed", error="boom")
    plan = build_plan([item("1", "h1")], {"1": failed})
    assert [i.article_id for i in plan.add] == ["1"]


def test_removed_upstream_is_marked_for_removal():
    plan = build_plan([item("1", "h1")], {"1": indexed("h1"), "2": indexed("x")})
    assert [aid for aid, _ in plan.remove] == ["2"]


def test_each_article_lands_in_exactly_one_bucket():
    scraped = [item("1", "a"), item("2", "b"), item("3", "c"), item("4", "d")]
    known = {"1": indexed("a"), "2": indexed("old"), "5": indexed("e")}
    plan = build_plan(scraped, known)
    buckets = [plan.add, plan.update, plan.skip]
    ids = [i.article_id for b in buckets for i in b]
    assert sorted(ids) == ["1", "2", "3", "4"]
    assert len(ids) == len(set(ids))
    assert [aid for aid, _ in plan.remove] == ["5"]
