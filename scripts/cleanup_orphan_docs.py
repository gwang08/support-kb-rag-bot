"""Delete File Search documents that the local manifest does not reference.

Orphans appear when two runners write to the same store with separate state files.
Default is a dry run (prints the list). Pass --apply to delete them.

Usage: python scripts/cleanup_orphan_docs.py [--apply]
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import load_settings  # noqa: E402
from src.sync.file_search_store import delete_document, get_client, list_store_names_by_display_name  # noqa: E402
from src.sync.state_store import load_state  # noqa: E402


def main() -> int:
    apply = "--apply" in sys.argv
    settings = load_settings()
    state = load_state(settings.state_path)
    client = get_client(settings.gemini_api_key)
    stores = list_store_names_by_display_name(client, settings.store_display_name)
    if not stores:
        print("No store found")
        return 1
    store = stores[0]
    referenced = {rec.doc_name for rec in state.articles.values() if rec.doc_name}
    docs = list(client.file_search_stores.documents.list(parent=store))
    orphans = [d for d in docs if d.name not in referenced]
    print(json.dumps({"store": store, "documents": len(docs), "referenced": len(referenced), "orphans": len(orphans)}))
    for doc in orphans:
        print(f"ORPHAN {doc.name} | {doc.display_name}")
        if apply:
            delete_document(client, doc.name)
            print("  deleted")
    if not apply:
        print("dry run: pass --apply to delete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
