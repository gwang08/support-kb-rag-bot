"""Answer a question from the File Search store, with the grounding sources attached."""

import logging
import sys

from google import genai
from google.genai import types

from src.assistant.system_prompt import SYSTEM_PROMPT
from src.config import load_settings
from src.logging_setup import setup_logging
from src.sync.file_search_store import get_client
from src.sync.state_store import load_state

log = logging.getLogger(__name__)


def ask(client: genai.Client, model: str, store_name: str, question: str) -> tuple[str, list[dict]]:
    """Return (answer text, list of {title, uri} sources the model actually retrieved from)."""
    response = client.models.generate_content(
        model=model,
        contents=question,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.2,
            tools=[types.Tool(file_search=types.FileSearch(file_search_store_names=[store_name]))],
        ),
    )
    sources = _sources(response)
    return _with_verified_citations(response.text or "", sources), sources


def _with_verified_citations(text: str, sources: list[dict]) -> str:
    """Replace model-written 'Article URL:' lines with URLs of chunks actually retrieved.

    The model can invent URLs; retrieved metadata cannot. Max 3, per the assignment.
    """
    body = "\n".join(line for line in text.splitlines() if not line.strip().startswith("Article URL:"))
    citations = [f"Article URL: {src['url']}" for src in sources[:3]]
    return body.rstrip() + ("\n\n" + "\n".join(citations) if citations else "")


def _article_url(ctx) -> str:
    """Article URL stored as custom metadata at upload time; falls back to the document URI."""
    for item in ctx.custom_metadata or []:
        if item.key == "url" and item.string_value:
            return item.string_value
    return ctx.uri or ""


def _sources(response) -> list[dict]:
    """Collect retrieved chunks from grounding metadata, de-duplicated by article URL."""
    seen: dict[str, dict] = {}
    for candidate in response.candidates or []:
        meta = candidate.grounding_metadata
        for chunk in (meta.grounding_chunks if meta else None) or []:
            ctx = chunk.retrieved_context
            if not ctx:
                continue
            url = _article_url(ctx)
            if url and url not in seen:
                seen[url] = {"title": ctx.title or "", "url": url}
    return list(seen.values())


def main() -> int:
    setup_logging()
    if len(sys.argv) < 2:
        print('usage: python ask.py "your question"', file=sys.stderr)
        return 2
    settings = load_settings()
    client = get_client(settings.gemini_api_key)
    state = load_state(settings.state_path)
    if not state.store_name:
        print("No File Search store yet. Run main.py first.", file=sys.stderr)
        return 1
    answer, sources = ask(client, settings.gemini_model, state.store_name, " ".join(sys.argv[1:]))
    print(answer)
    print("\nSources:")
    for src in sources:
        print(f"- {src['title']} | {src['url']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
