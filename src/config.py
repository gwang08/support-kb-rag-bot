"""Load runtime settings from environment variables (and optional .env file)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    gemini_model: str
    store_display_name: str
    zendesk_base_url: str
    zendesk_locale: str
    data_dir: Path
    min_articles: int

    @property
    def articles_dir(self) -> Path:
        return self.data_dir / "articles"

    @property
    def state_path(self) -> Path:
        return self.data_dir / "state.json"


def load_settings(require_api_key: bool = True) -> Settings:
    """Read settings. Env vars win over .env values (Docker passes --env-file)."""
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    # The assignment's example uses API_KEY; accept it as an alias of GEMINI_API_KEY.
    api_key = (os.environ.get("GEMINI_API_KEY") or os.environ.get("API_KEY") or "").strip()
    if require_api_key and not api_key:
        raise RuntimeError("GEMINI_API_KEY (or API_KEY) is not set (use .env or --env-file)")
    data_dir = Path(os.environ.get("DATA_DIR", "data"))
    if not data_dir.is_absolute():
        data_dir = PROJECT_ROOT / data_dir
    return Settings(
        gemini_api_key=api_key,
        gemini_model=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"),
        store_display_name=os.environ.get("FILE_SEARCH_STORE_NAME", "support-kb"),
        zendesk_base_url=os.environ.get("ZENDESK_BASE_URL", "https://support.optisigns.com").rstrip("/"),
        zendesk_locale=os.environ.get("ZENDESK_LOCALE", "en-us"),
        data_dir=data_dir,
        min_articles=int(os.environ.get("MIN_ARTICLES", "30")),
    )
