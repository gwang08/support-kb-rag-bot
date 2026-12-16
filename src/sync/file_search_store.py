"""Thin wrapper over the Gemini File Search API (google-genai SDK).

Gemini manages chunking and embeddings itself; we only create the store,
upload documents, poll their indexing operations and delete them.
"""

import logging
import time
from pathlib import Path

from google import genai

log = logging.getLogger(__name__)

POLL_SECONDS = 3
POLL_TIMEOUT_SECONDS = 600
UPLOAD_ATTEMPTS = 3


def get_client(api_key: str) -> genai.Client:
    return genai.Client(api_key=api_key)


def list_store_names_by_display_name(client: genai.Client, display_name: str) -> list[str]:
    """All store resource names with this display name (usually one)."""
    return [s.name for s in client.file_search_stores.list() if s.display_name == display_name]


def ensure_store(client: genai.Client, display_name: str, known_name: str | None) -> str:
    """Reuse the store recorded in state, else an existing one with this display name, else create."""
    if known_name:
        return known_name
    for store in client.file_search_stores.list():
        if store.display_name == display_name:
            return store.name
    store = client.file_search_stores.create(config={"display_name": display_name})
    log.info("store created", extra={"data": {"store": store.name}})
    return store.name


def upload_document(
    client: genai.Client, store_name: str, path: Path, display_name: str, metadata: dict[str, str]
) -> str:
    """Upload one Markdown file, wait for indexing, return the document resource name.

    Retries the whole upload on transient failure. Raises after UPLOAD_ATTEMPTS.
    """
    last_error: Exception | None = None
    for attempt in range(1, UPLOAD_ATTEMPTS + 1):
        try:
            operation = client.file_search_stores.upload_to_file_search_store(
                file_search_store_name=store_name,
                file=str(path),
                config={
                    "display_name": display_name,
                    "mime_type": "text/markdown",
                    "custom_metadata": [{"key": k, "string_value": v} for k, v in metadata.items()],
                },
            )
            return _wait_for_document(client, operation)
        except Exception as exc:  # network, quota, or indexing failure
            last_error = exc
            log.warning("upload attempt failed", extra={"data": {"attempt": attempt, "error": str(exc)}})
            time.sleep(2**attempt)
    raise RuntimeError(f"upload failed after {UPLOAD_ATTEMPTS} attempts: {last_error}")


def _wait_for_document(client: genai.Client, operation) -> str:
    deadline = time.monotonic() + POLL_TIMEOUT_SECONDS
    while not operation.done:
        if time.monotonic() > deadline:
            raise TimeoutError("indexing operation did not finish in time")
        time.sleep(POLL_SECONDS)
        operation = client.operations.get(operation)
    if operation.error:
        raise RuntimeError(f"indexing failed: {operation.error}")
    return operation.response.document_name


def delete_document(client: genai.Client, doc_name: str) -> None:
    client.file_search_stores.documents.delete(name=doc_name, config={"force": True})


def store_stats(client: genai.Client, store_name: str) -> dict:
    """Store-level counts exposed by the API (chunk counts are NOT exposed)."""
    store = client.file_search_stores.get(name=store_name)
    return {
        "active_documents": store.active_documents_count,
        "pending_documents": store.pending_documents_count,
        "failed_documents": store.failed_documents_count,
        "size_bytes": store.size_bytes,
    }

