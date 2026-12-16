"""Scrape help-center articles, convert to Markdown and save one file per article.

Each file starts with a small header so the assistant can cite the real article URL.
"""

import hashlib
import logging
import re
from dataclasses import dataclass
from pathlib import Path

from src.config import Settings
from src.scraper.html_to_markdown import html_to_markdown
from src.scraper.zendesk_client import iter_articles

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ScrapedArticle:
    article_id: str
    title: str
    url: str
    updated_at: str
    content_hash: str
    path: Path


def slugify(text: str, max_len: int = 80) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:max_len].strip("-") or "article"


def build_document(article: dict, body_md: str) -> str:
    """Front matter + body. The header lines are what the model sees and cites."""
    return (
        f"# {article['title']}\n\n"
        f"Article URL: {article['html_url']}\n"
        f"Last updated: {article['updated_at']}\n\n"
        f"{body_md}"
    )


def content_hash(document: str) -> str:
    return hashlib.sha256(document.encode("utf-8")).hexdigest()


def scrape_all(settings: Settings) -> list[ScrapedArticle]:
    """Scrape every published article, write files, return metadata.

    Raises if fewer than MIN_ARTICLES are found, so a broken scrape never
    looks like a successful run that deletes the whole knowledge base.
    """
    settings.articles_dir.mkdir(parents=True, exist_ok=True)
    results: list[ScrapedArticle] = []
    for article in iter_articles(settings.zendesk_base_url, settings.zendesk_locale):
        try:
            body_md = html_to_markdown(article.get("body") or "", settings.zendesk_base_url)
        except Exception:  # one bad article must not stop the whole run
            log.exception("convert failed", extra={"data": {"article_id": article.get("id")}})
            continue
        document = build_document(article, body_md)
        article_id = str(article["id"])
        path = settings.articles_dir / f"{article_id}-{slugify(article['title'])}.md"
        path.write_text(document, encoding="utf-8")
        results.append(
            ScrapedArticle(
                article_id=article_id,
                title=article["title"],
                url=article["html_url"],
                updated_at=article["updated_at"],
                content_hash=content_hash(document),
                path=path,
            )
        )
    if len(results) < settings.min_articles:
        raise RuntimeError(f"only {len(results)} articles scraped; expected at least {settings.min_articles}")
    _remove_stale_files(settings.articles_dir, {a.path.name for a in results})
    log.info("scrape complete", extra={"data": {"total": len(results)}})
    return results


def _remove_stale_files(articles_dir: Path, keep: set[str]) -> None:
    """Delete local files for articles that no longer exist upstream."""
    for path in articles_dir.glob("*.md"):
        if path.name not in keep:
            path.unlink()
