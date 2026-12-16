"""Local manifest (data/state.json) mapping article IDs to Gemini File Search documents.

Written only after an upload is confirmed, so a crashed run retries cleanly next time.
"""

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class DocRecord:
    content_hash: str
    title: str
    url: str
    status: str  # "indexed" | "failed"
    doc_name: str | None = None  # fileSearchStores/<store>/documents/<doc>
    error: str | None = None


@dataclass
class State:
    store_name: str | None = None
    articles: dict[str, DocRecord] = field(default_factory=dict)


def load_state(path: Path) -> State:
    if not path.exists():
        return State()
    raw = json.loads(path.read_text(encoding="utf-8"))
    return State(
        store_name=raw.get("store_name"),
        articles={k: DocRecord(**v) for k, v in raw.get("articles", {}).items()},
    )


def save_state(path: Path, state: State) -> None:
    """Atomic write: write temp file, then rename, so state is never half-written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "store_name": state.store_name,
        "articles": {k: asdict(v) for k, v in state.articles.items()},
    }
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, path)
