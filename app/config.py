"""Site configuration and legacy redirect map."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def env_flag(name: str, default: str = "0", *, truthy: tuple[str, ...] = ("1", "true", "yes", "on")) -> bool:
    """Parse a boolean-ish env var the way this codebase's feature flags do."""
    return os.getenv(name, default).strip().lower() in truthy


FAMILY_SITE_ID = "jpcampus"
BASE_DIR = Path(__file__).resolve().parent
REDIRECT_MAP_PATH = BASE_DIR / "redirects.json"

DOMAIN = os.getenv("SITE_DOMAIN", "https://jpcampus.net").rstrip("/")
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY")
ADS_TXT_CONTENT = os.getenv(
    "ADS_TXT_CONTENT",
    "google.com, pub-8780435268193938, DIRECT, f08c47fec0942fa0",
)
GA_MEASUREMENT_ID = os.getenv("GA_MEASUREMENT_ID", "G-EDJL0618LL")
ADSENSE_CLIENT_ID = os.getenv("ADSENSE_CLIENT_ID", "ca-pub-8780435268193938")

# Stay map/cards/nearby UI (seed + /stay/{id} kept; set true to re-enable)
SHOW_STAYS_UI = env_flag("SHOW_STAYS_UI", "0")

# Pre-slug school IDs from older crawls (GSC 404s): /school/L002, /school/B810, /school/5028
_LEGACY_SCHOOL_CODE_RE = re.compile(r"^/school/(?:[A-Z]\d+|\d+)$")
# Pre-slug university shortcuts: /school/U_TOKYO, /school/U_WASEDA
_LEGACY_UNIV_CODE_RE = re.compile(r"^/school/U_[A-Z0-9_]+$")


def load_redirect_map() -> dict[str, str]:
    if not REDIRECT_MAP_PATH.exists():
        return {}
    try:
        with open(REDIRECT_MAP_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return {str(k): str(v) for k, v in data.items()}
    except Exception:
        pass
    return {}


REDIRECT_MAP = load_redirect_map()


def redirect_target(path: str) -> str | None:
    normalized = path.rstrip("/") or "/"
    target = REDIRECT_MAP.get(normalized) or REDIRECT_MAP.get(f"{normalized}/")
    if not target:
        if _LEGACY_UNIV_CODE_RE.match(normalized):
            target = "/universities"
        elif _LEGACY_SCHOOL_CODE_RE.match(normalized):
            target = "/schools"
        else:
            return None
    if not target.startswith("/"):
        return f"/{target}"
    if target == normalized:
        return None
    return target
