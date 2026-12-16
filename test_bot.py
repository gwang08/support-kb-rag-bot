"""Sanity test for OptiBot against the real Gemini File Search store.

Asks the assignment's sample question, then checks:
- answer is non-empty and has at most 5 bullet points
- at least one "Article URL:" line, at most 3
- every cited URL is a support.optisigns.com article that was retrieved from the store

Exit 0 when all checks pass, 1 otherwise. Requires a synced store (run main.py first).
"""

import sys

from src.assistant.ask import ask
from src.config import load_settings
from src.logging_setup import setup_logging
from src.sync.file_search_store import get_client, list_store_names_by_display_name

QUESTION = "How do I add a YouTube video?"


def check(answer: str, sources: list[dict]) -> list[tuple[str, bool]]:
    lines = answer.splitlines()
    bullets = [line for line in lines if line.strip().startswith(("* ", "- "))]
    cited = [line.split("Article URL:", 1)[1].strip() for line in lines if line.strip().startswith("Article URL:")]
    source_urls = {src["url"] for src in sources}
    return [
        ("answer is non-empty", bool(answer.strip())),
        ("at most 5 bullet points", len(bullets) <= 5),
        ("1-3 'Article URL:' lines", 1 <= len(cited) <= 3),
        ("cited URLs are support.optisigns.com articles", all(u.startswith("https://support.optisigns.com/") for u in cited)),
        ("cited URLs were retrieved from the store", all(u in source_urls for u in cited)),
    ]


def main() -> int:
    setup_logging()
    settings = load_settings()
    client = get_client(settings.gemini_api_key)
    stores = list_store_names_by_display_name(client, settings.store_display_name)
    if not stores:
        print(f"No File Search store named '{settings.store_display_name}'. Run main.py first.")
        return 1
    answer, sources = ask(client, settings.gemini_model, stores[0], QUESTION)

    print(f"QUESTION: {QUESTION}")
    print(f"STORE: {stores[0]}")
    print("ANSWER:")
    print(answer)
    print("SOURCES:")
    for src in sources:
        print(f"- {src['title']} | {src['url']}")

    results = check(answer, sources)
    print("CHECKS:")
    for label, ok in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {label}")
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    sys.exit(main())
