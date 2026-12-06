"""FastAPI application entrypoint."""
from __future__ import annotations

import logging
import os
from urllib.parse import urlencode

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.bot_filter import describe_traffic
from app.config import DOMAIN, redirect_target
from app.deps import configure_template_globals
from app.reactions import router as reactions_router
from app.routes.pages import router as pages_router
from app.routes.social import router as social_router
from app.routes.tools import router as tools_router
from app.waitlist import router as waitlist_router
from app.utils import CONTENT_DIR, STATIC_DIR

load_dotenv()

traffic_logger = logging.getLogger("jpcampus.traffic")

app = FastAPI()

configure_template_globals()

if not os.path.exists(CONTENT_DIR):
    os.makedirs(CONTENT_DIR)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def _seo_cleanup_redirect(request: Request) -> RedirectResponse | None:
    """Collapse crawlable junk query URLs onto canonical destinations."""
    if request.method not in {"GET", "HEAD"}:
        return None
    path = request.url.path
    if path.startswith("/api") or path.startswith("/static"):
        return None

    params = request.query_params
    add_compare = (params.get("add_compare") or "").strip()
    if add_compare:
        target = f"/school/{add_compare}"
        if params.get("lang") == "kr":
            target = f"{target}?lang=kr"
        return RedirectResponse(url=target, status_code=301)

    # English canonicals are bare paths; drop explicit ?lang=en.
    if params.get("lang") == "en":
        kept = [(k, v) for k, v in params.multi_items() if k != "lang"]
        query = urlencode(kept)
        target = f"{path}?{query}" if query else path
        return RedirectResponse(url=target, status_code=301)

    return None


@app.middleware("http")
async def legacy_redirect_middleware(request: Request, call_next):
    cleanup = _seo_cleanup_redirect(request)
    if cleanup is not None:
        return cleanup

    response = await call_next(request)
    if response.status_code != 404:
        return response
    if request.url.path.startswith("/api") or request.url.path.startswith("/static"):
        return response

    target = redirect_target(request.url.path)
    if not target:
        return response

    # Keep Korean locale only; drop crawl junk like add_compare / lang=en.
    if request.query_params.get("lang") == "kr" and "?" not in target:
        redirect_url = f"{target}?lang=kr"
    else:
        redirect_url = target
    return RedirectResponse(url=redirect_url, status_code=301)


@app.middleware("http")
async def bot_traffic_filter_middleware(request: Request, call_next):
    """Flags suspected bot/script traffic and logs Direct-attribution gaps.

    Never blocks a request -- legitimate search/social crawlers must still
    reach every page for SEO and social card previews. `request.state`
    carries the flag so templates can skip firing GA for suspected bots,
    which is the main source of bot-inflated "Direct" sessions. Requests
    tagged with a known app/email/SNS utm_source are also logged, so the
    86% Direct figure can be split against real acquisition-channel volume.
    """
    is_static_or_api = request.url.path.startswith(("/api", "/static"))
    info = None if is_static_or_api else describe_traffic(request)
    request.state.is_suspected_bot = bool(info and info["is_suspected_bot"])
    request.state.is_mobile = bool(info and info["is_mobile"])

    if info and (
        info["is_suspected_bot"]
        or info["referer_without_utm"]
        or info["is_direct_session"]
        or info["utm_channel"] != "none"
        or info["mobile_flagged_as_bot"]
    ):
        traffic_logger.info("traffic_flag %s", info)

    return await call_next(request)


app.include_router(reactions_router, prefix="/api")
app.include_router(waitlist_router, prefix="/api")
app.include_router(pages_router)
app.include_router(tools_router)
app.include_router(social_router)

# Anonymous visit log for Starful HQ「이용자 보기」
from pathlib import Path as _Path
import sys as _sys
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
try:
    from visitkit.fastapi_api import register_visitlog
    register_visitlog(app, site_id="jpcampus", db_path=_Path(__file__).resolve().parents[1] / "data" / "visitlog.sqlite3")
except Exception as _exc:  # keep site up if visitkit missing
    traffic_logger.warning("visitlog not registered: %s", _exc)

__all__ = ["app", "DOMAIN"]
