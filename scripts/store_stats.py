"""Print the File Search store stats for the support KB (for demos and checks).

Usage: python scripts/store_stats.py   (reads GEMINI_API_KEY from .env or the environment)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import load_settings  # noqa: E402
from src.sync.file_search_store import get_client, list_store_names_by_display_name  # noqa: E402


def main() -> int:
    settings = load_settings()
    client = get_client(settings.gemini_api_key)
    names = list_store_names_by_display_name(client, settings.store_display_name)
    if not names:
        print(f"No store named '{settings.store_display_name}'")
        return 1
    store = client.file_search_stores.get(name=names[0])
    print(f"store: {store.name}")
    print(f"display_name: {store.display_name}")
    print(f"active_documents: {store.active_documents_count}")
    print(f"pending_documents: {store.pending_documents_count}")
    print(f"failed_documents: {store.failed_documents_count}")
    print(f"size_bytes: {store.size_bytes}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
