from __future__ import annotations

import asyncio
import hmac
import logging
import random
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from email.utils import formatdate, parsedate_to_datetime
from typing import Any

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from wechat_rss_minimal.admin_ui import render_admin_ui
from wechat_rss_minimal.config import TZ_SHANGHAI, Settings
from wechat_rss_minimal.db import Database
from wechat_rss_minimal.rss import compute_feed_etag, render_opml, render_rss
from wechat_rss_minimal.sync import sync_all
from wechat_rss_minimal.url_utils import (
    biz_to_mp_wxs,
    biz_to_slug,
    extract_biz_from_url,
    resolve_account_from_url,
)
from wechat_rss_minimal.weread_client import (
    WeReadClient,
    parse_cookie_string,
    sanitize_cookie_header,
)

logger = logging.getLogger(__name__)

DEFAULT_CATEGORY = "WeChat"
MAX_BATCH_IMPORT_ITEMS = 50
_SPLIT_TOKEN_RE = re.compile(r"[\s\u3000,;；、]+")


def _normalize_category(raw: str | None, fallback: str = DEFAULT_CATEGORY) -> str:
    val = (raw or "").strip() or fallback
    if len(val) > 64 or any(ord(ch) < 32 for ch in val):
        raise ValueError("分类名称无效（长度不能超过 64 且不能包含控制字符）")
    return val


def _looks_like_source_token(token: str) -> bool:
    t = token.strip()
    if not t:
        return False
    if t.startswith(("http://", "https://")):
        return True
    try:
        biz_to_mp_wxs(t)
        return True
    except ValueError:
        return False


def _parse_batch_entries(raw_text: str, default_category: str) -> list[dict[str, str]]:
    """Parse newline- or whitespace-separated URLs/__biz, plus optional CSV `source,name[,cat]`."""
    entries: list[dict[str, str]] = []
    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        if "," in line:
            parts = [p.strip() for p in line.split(",")]
            first = parts[0]
            second = parts[1] if len(parts) > 1 else ""
            # Treat as `source,name[,category]` when first is a single token and second is a name.
            if (
                first
                and not re.search(r"\s", first)
                and second
                and not _looks_like_source_token(second)
            ):
                entries.append(
                    {
                        "source": first,
                        "name": second,
                        "category": parts[2] if len(parts) > 2 and parts[2] else default_category,
                    }
                )
                continue

        for token in _SPLIT_TOKEN_RE.split(line):
            cleaned = token.strip()
            if cleaned:
                entries.append(
                    {
                        "source": cleaned,
                        "name": "",
                        "category": default_category,
                    }
                )
    return entries


class AuthUpdatePayload(BaseModel):
    cookie: str


class AccountCheckPayload(BaseModel):
    input: str


class AccountCreatePayload(BaseModel):
    biz: str
    name: str
    category: str = DEFAULT_CATEGORY
    sync_now: bool = False


class AccountUpdatePayload(BaseModel):
    name: str | None = None
    sync_interval_hours: float | None = None


class RuntimeSettingsPayload(BaseModel):
    sync_interval_hours: float
    quiet_hours: str = ""
    feed_title_prefix: str = ""


class AccountBatchImportPayload(BaseModel):
    lines: str
    default_category: str = DEFAULT_CATEGORY
    auto_sync: bool = False


def _seconds_until_next_sync_time(
    times: list[tuple[int, int]],
    now: datetime | None = None,
) -> tuple[float, datetime]:
    """Return (wait_seconds, next_run_dt) in Asia/Shanghai strictly after `now`."""
    current = (now or datetime.now(TZ_SHANGHAI)).astimezone(TZ_SHANGHAI)
    candidates: list[datetime] = []
    for day_offset in (0, 1):
        base_day = current.date() + timedelta(days=day_offset)
        for hour, minute in times:
            dt = datetime(
                base_day.year,
                base_day.month,
                base_day.day,
                hour,
                minute,
                0,
                tzinfo=TZ_SHANGHAI,
            )
            if dt > current:
                candidates.append(dt)
    next_run = min(candidates)
    wait_seconds = max(1.0, (next_run - current).total_seconds())
    return wait_seconds, next_run


def _is_in_quiet_hours(dt: datetime, quiet: tuple[int, int]) -> bool:
    """Return True if `dt` (in Asia/Shanghai) falls inside quiet window [start_min, end_min)."""
    local = dt.astimezone(TZ_SHANGHAI)
    cur_min = local.hour * 60 + local.minute
    start_min, end_min = quiet
    if start_min < end_min:
        return start_min <= cur_min < end_min
    return cur_min >= start_min or cur_min < end_min


def _seconds_until_quiet_end(dt: datetime, quiet: tuple[int, int]) -> float:
    """Return seconds from `dt` until quiet hours end in Asia/Shanghai (at least 1.0s)."""
    local = dt.astimezone(TZ_SHANGHAI)
    _, end_min = quiet
    end_hour, end_minute = divmod(end_min, 60)
    target = datetime(
        local.year, local.month, local.day, end_hour, end_minute, 0, tzinfo=TZ_SHANGHAI
    )
    if target <= local:
        target += timedelta(days=1)
    return max(1.0, (target - local).total_seconds())


def _compute_due_accounts_and_wait(
    accounts: list[dict[str, Any]],
    settings: Settings,
    now: datetime | None = None,
    *,
    next_global_run: datetime | None = None,
) -> tuple[list[str], float, datetime | None]:
    """Compute which accounts are due to sync and how long to wait until the next wake-up."""
    current = (now or datetime.now(TZ_SHANGHAI)).astimezone(TZ_SHANGHAI)
    default_interval_s = max(60.0, settings.sync_interval_hours * 3600.0)
    quiet = settings.parsed_quiet_hours()
    fixed_times = settings.parsed_sync_times()

    if fixed_times and next_global_run is None:
        _, next_global_run = _seconds_until_next_sync_time(fixed_times, now=current)

    if quiet is not None and _is_in_quiet_hours(current, quiet):
        return ([], _seconds_until_quiet_end(current, quiet), next_global_run)

    now_ts = current.timestamp()
    due_bizs: list[str] = []
    min_wait: float | None = None
    global_accounts: list[dict[str, Any]] = []

    for acc in accounts:
        custom_hours = acc.get("sync_interval_hours")
        if custom_hours is not None:
            interval_s = max(1800.0, float(custom_hours) * 3600.0)
            last_ts = acc.get("last_synced_at")
            if not last_ts or now_ts >= float(last_ts) + interval_s:
                due_bizs.append(acc["biz"])
                min_wait = interval_s if min_wait is None else min(min_wait, interval_s)
            else:
                remaining = float(last_ts) + interval_s - now_ts
                min_wait = remaining if min_wait is None else min(min_wait, remaining)
        else:
            global_accounts.append(acc)

    if fixed_times:
        assert next_global_run is not None
        if current >= next_global_run:
            for acc in global_accounts:
                due_bizs.append(acc["biz"])
            _, next_global_run = _seconds_until_next_sync_time(fixed_times, now=current)
        if global_accounts:
            global_wait = max(1.0, (next_global_run - current).total_seconds())
            min_wait = global_wait if min_wait is None else min(min_wait, global_wait)
    else:
        for acc in global_accounts:
            last_ts = acc.get("last_synced_at")
            if not last_ts or now_ts >= float(last_ts) + default_interval_s:
                due_bizs.append(acc["biz"])
                min_wait = (
                    default_interval_s
                    if min_wait is None
                    else min(min_wait, default_interval_s)
                )
            else:
                remaining = float(last_ts) + default_interval_s - now_ts
                min_wait = remaining if min_wait is None else min(min_wait, remaining)

    wait_seconds = max(60.0, min_wait if min_wait is not None else default_interval_s)
    return (due_bizs, wait_seconds, next_global_run)


def _effective_settings(base: Settings, db: Database) -> Settings:
    """Merge persisted runtime settings overrides (from /admin/ui) over base .env Settings."""
    overrides = db.get_runtime_settings()
    if not overrides:
        return base
    updates: dict[str, Any] = {}
    if "sync_interval_hours" in overrides:
        updates["sync_interval_hours"] = float(overrides["sync_interval_hours"])
        updates["sync_times"] = ""
    if "quiet_hours" in overrides:
        updates["quiet_hours"] = str(overrides["quiet_hours"])
    if "feed_title_prefix" in overrides:
        updates["feed_title_prefix"] = str(overrides["feed_title_prefix"])
    return base.model_copy(update=updates) if updates else base


async def _wait_for_events(
    stop_event: asyncio.Event,
    reload_event: asyncio.Event,
    timeout: float,
) -> str:
    """Wait for stop_event, reload_event, or timeout. Returns 'stop' | 'reload' | 'timeout'."""
    stop_task = asyncio.create_task(stop_event.wait())
    reload_task = asyncio.create_task(reload_event.wait())
    try:
        done, pending = await asyncio.wait(
            {stop_task, reload_task},
            timeout=timeout,
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
        if stop_task in done:
            return "stop"
        if reload_task in done:
            reload_event.clear()
            return "reload"
        return "timeout"
    finally:
        for task in (stop_task, reload_task):
            if not task.done():
                task.cancel()


async def _scheduler_loop(
    db: Database,
    base_settings: Settings,
    stop_event: asyncio.Event,
    reload_event: asyncio.Event,
    sync_lock: asyncio.Lock,
) -> None:
    eff = _effective_settings(base_settings, db)
    fixed_times = eff.parsed_sync_times()
    if fixed_times:
        labels = ", ".join(f"{h:02d}:{m:02d}" for h, m in fixed_times)
        schedule_desc = f"daily Asia/Shanghai times: {labels}"
    else:
        schedule_desc = f"interval={eff.sync_interval_hours:.1f}h"
    logger.info(
        "Background sync scheduler enabled (%s, jitter=0..%.0fm, quiet_hours=%s)",
        schedule_desc,
        eff.sync_jitter_minutes,
        eff.quiet_hours or "off",
    )

    next_global_run: datetime | None = None
    if fixed_times:
        _, next_global_run = _seconds_until_next_sync_time(fixed_times)

    while not stop_event.is_set():
        eff = _effective_settings(base_settings, db)
        jitter_max_s = max(0.0, eff.sync_jitter_minutes * 60.0)
        default_interval_s = max(60.0, eff.sync_interval_hours * 3600.0)
        quiet = eff.parsed_quiet_hours()
        if not eff.parsed_sync_times():
            next_global_run = None

        accounts = db.list_accounts(enabled_only=True)
        due_bizs, wait_seconds, next_global_run = _compute_due_accounts_and_wait(
            accounts, eff, next_global_run=next_global_run
        )

        if not due_bizs:
            jitter_s = random.uniform(0.0, jitter_max_s) if jitter_max_s > 0 else 0.0
            sleep_s = wait_seconds + jitter_s
            logger.info("No accounts due; next scheduler wake-up in %.0fs", sleep_s)
            reason = await _wait_for_events(stop_event, reload_event, sleep_s)
            if reason == "stop":
                break
            continue

        auth = db.get_auth()
        if auth["status"] == "unconfigured":
            logger.info("Skipping scheduled sync: auth not configured")
            idle_wait = max(300.0, min(default_interval_s, 1800.0))
            reason = await _wait_for_events(stop_event, reload_event, idle_wait)
            if reason == "stop":
                break
            continue
        if auth["status"] in ("expired", "rate_limited"):
            logger.warning(
                "Skipping scheduled sync: auth_status=%s (%s)",
                auth["status"],
                auth["last_error"],
            )
            idle_wait = max(300.0, min(default_interval_s, 1800.0))
            reason = await _wait_for_events(stop_event, reload_event, idle_wait)
            if reason == "stop":
                break
            continue

        try:
            async with sync_lock:
                eff = _effective_settings(base_settings, db)
                with WeReadClient() as client:
                    summary = await asyncio.to_thread(
                        sync_all, db, client, eff, only_bizs=set(due_bizs)
                    )
            logger.info(
                "Scheduled sync finished for %d due account(s): status=%s",
                len(due_bizs),
                summary["status"],
            )
        except Exception:
            logger.exception("Scheduled sync crashed")

        eff = _effective_settings(base_settings, db)
        jitter_max_s = max(0.0, eff.sync_jitter_minutes * 60.0)
        quiet = eff.parsed_quiet_hours()
        refreshed_accounts = db.list_accounts(enabled_only=True)
        _, next_wait, next_global_run = _compute_due_accounts_and_wait(
            refreshed_accounts, eff, next_global_run=next_global_run
        )
        jitter_s = random.uniform(0.0, jitter_max_s) if jitter_max_s > 0 else 0.0
        sleep_s = next_wait + jitter_s
        if quiet is not None:
            logger.info(
                "Next scheduled sync check in %.0fs (quiet_hours=%s)",
                sleep_s,
                eff.quiet_hours,
            )
        else:
            logger.info("Next scheduled sync check in %.0fs", sleep_s)
        reason = await _wait_for_events(stop_event, reload_event, sleep_s)
        if reason == "stop":
            break


def create_app(settings: Settings | None = None) -> FastAPI:
    for noisy_logger in ("httpcore", "httpx"):
        lg = logging.getLogger(noisy_logger)
        if lg.level == logging.NOTSET or lg.level < logging.WARNING:
            lg.setLevel(logging.WARNING)
    cfg = settings or Settings()
    db = Database(cfg.db_path)

    reload_event = asyncio.Event()
    sync_lock = asyncio.Lock()
    bg_state: dict[str, Any] = {
        "task": None,
        "pending": set(),
        "in_flight": 0,
    }

    async def _run_sync_locked(
        *,
        only_slug: str | None = None,
        only_bizs: set[str] | None = None,
    ) -> dict[str, Any]:
        async with sync_lock:
            eff = _effective_settings(cfg, db)
            with WeReadClient() as client:
                return await asyncio.to_thread(
                    sync_all,
                    db,
                    client,
                    eff,
                    only_slug=only_slug,
                    only_bizs=only_bizs,
                )

    async def _bg_sync_worker() -> None:
        while bg_state["pending"]:
            if db.get_auth()["status"] != "ok":
                bg_state["pending"].clear()
                break
            batch = set(bg_state["pending"])
            bg_state["pending"].clear()
            bg_state["in_flight"] = len(batch)
            try:
                summary = await _run_sync_locked(only_bizs=batch)
                logger.info(
                    "Background batch sync finished for %d account(s): status=%s",
                    len(batch),
                    summary["status"],
                )
                if summary["status"] in ("expired", "rate_limited"):
                    bg_state["pending"].clear()
                    break
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Background batch sync crashed")
            finally:
                bg_state["in_flight"] = 0

    def _enqueue_bg_sync(bizs: list[str]) -> int:
        if not bizs or db.get_auth()["status"] != "ok":
            return 0
        bg_state["pending"].update(bizs)
        task: asyncio.Task[None] | None = bg_state["task"]
        if task is None or task.done():
            bg_state["task"] = asyncio.create_task(_bg_sync_worker())
        return len(bizs)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        stop_event = asyncio.Event()
        task: asyncio.Task[None] | None = None
        if cfg.enable_scheduler:
            task = asyncio.create_task(
                _scheduler_loop(db, cfg, stop_event, reload_event, sync_lock)
            )
        try:
            yield
        finally:
            stop_event.set()
            bg_task: asyncio.Task[None] | None = bg_state["task"]
            if bg_task is not None and not bg_task.done():
                bg_task.cancel()
                try:
                    await bg_task
                except asyncio.CancelledError:
                    pass
            if task is not None:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

    app = FastAPI(
        title="wechat-rss-minimal",
        version="0.2.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.state.db = db

    def require_admin(x_admin_token: str | None = Header(default=None)) -> None:
        if cfg.admin_token:
            if not x_admin_token or not hmac.compare_digest(x_admin_token, cfg.admin_token):
                raise HTTPException(status_code=401, detail="Invalid X-Admin-Token")
            return
        if cfg.allow_anonymous_admin:
            return
        raise HTTPException(status_code=403, detail="Admin API disabled (ADMIN_TOKEN not set)")

    @app.get("/health")
    def health() -> JSONResponse:
        summary = db.get_health_summary()
        status_code = 503 if summary["auth_status"] in ("expired", "rate_limited") else 200
        return JSONResponse(content=summary, status_code=status_code)

    @app.get("/feed/{slug}.xml")
    def get_feed(slug: str, request: Request) -> Response:
        account = db.get_account_by_slug(slug)
        if account is None or not account.get("enabled", 1):
            raise HTTPException(status_code=404, detail="Feed not found")

        articles = db.list_ok_articles(account["biz"], limit=cfg.max_feed_items)
        etag, last_mod_ts = compute_feed_etag(account, articles)
        last_mod_http = formatdate(last_mod_ts, usegmt=True) if last_mod_ts > 0 else None

        inm = request.headers.get("if-none-match")
        if inm and (inm.strip() == etag or inm.strip() == f"W/{etag}"):
            headers = {"ETag": etag}
            if last_mod_http:
                headers["Last-Modified"] = last_mod_http
            return Response(status_code=304, headers=headers)

        ims = request.headers.get("if-modified-since")
        if ims and last_mod_ts > 0:
            try:
                ims_ts = int(parsedate_to_datetime(ims).timestamp())
                if last_mod_ts <= ims_ts:
                    headers = {"ETag": etag}
                    if last_mod_http:
                        headers["Last-Modified"] = last_mod_http
                    return Response(status_code=304, headers=headers)
            except (TypeError, ValueError):
                pass

        eff = _effective_settings(cfg, db)
        xml_body = render_rss(
            account,
            articles,
            base_url=eff.normalized_feed_base_url,
            title_prefix=eff.feed_title_prefix,
        )
        headers = {
            "ETag": etag,
            "Cache-Control": "public, max-age=300",
        }
        if last_mod_http:
            headers["Last-Modified"] = last_mod_http
        return Response(
            content=xml_body,
            media_type="application/rss+xml; charset=utf-8",
            headers=headers,
        )

    @app.get("/opml.xml")
    def get_opml() -> Response:
        accounts = db.list_accounts(enabled_only=True)
        eff = _effective_settings(cfg, db)
        xml_body = render_opml(
            accounts,
            base_url=eff.normalized_feed_base_url,
            title_prefix=eff.feed_title_prefix,
        )
        return Response(content=xml_body, media_type="application/xml; charset=utf-8")

    @app.get("/admin/ui")
    def admin_ui(request: Request) -> HTMLResponse:
        anonymous = not cfg.admin_token and cfg.allow_anonymous_admin
        is_local = (request.url.hostname or "").lower() in {"localhost", "127.0.0.1"}
        foundry_mode = is_local and request.query_params.get("foundry") == "1"
        return HTMLResponse(
            content=render_admin_ui(anonymous_admin=anonymous, foundry_mode=foundry_mode)
        )

    def _attach_article_stats(
        acc: dict[str, Any], ok_articles: list[dict[str, Any]]
    ) -> dict[str, Any]:
        enriched = dict(acc)
        enriched["article_count"] = len(ok_articles)
        timed = [a for a in ok_articles if a.get("fetched_at") is not None]
        if timed:
            latest = max(timed, key=lambda a: (int(a["fetched_at"]), int(a.get("id") or 0)))
            enriched["latest_published_at"] = latest.get("published_at")
            enriched["latest_fetched_at"] = latest.get("fetched_at")
        else:
            enriched["latest_published_at"] = None
            enriched["latest_fetched_at"] = None
        return enriched

    def _format_account(acc: dict[str, Any]) -> dict[str, Any]:
        slug = acc["slug"]
        latest_pub = acc.get("latest_published_at")
        latest_fetched = acc.get("latest_fetched_at")
        latest_lag_seconds = (
            max(0, int(latest_fetched) - int(latest_pub))
            if latest_pub is not None and latest_fetched is not None
            else None
        )
        return {
            "biz": acc["biz"],
            "slug": slug,
            "name": acc["name"],
            "category": acc["category"],
            "enabled": bool(acc.get("enabled", 1)),
            "sync_interval_hours": acc.get("sync_interval_hours"),
            "article_count": acc.get("article_count", 0),
            "last_synced_at": acc.get("last_synced_at"),
            "last_error": acc.get("last_error") or None,
            "latest_published_at": latest_pub,
            "latest_fetched_at": latest_fetched,
            "latest_lag_seconds": latest_lag_seconds,
            "feed_url": f"{cfg.normalized_feed_base_url}/feed/{slug}.xml",
        }

    @app.get("/admin/accounts", dependencies=[Depends(require_admin)])
    def list_admin_accounts() -> dict[str, Any]:
        accounts = [_format_account(a) for a in db.list_accounts(enabled_only=False)]
        return {
            "accounts": accounts,
            "opml_url": f"{cfg.normalized_feed_base_url}/opml.xml",
        }

    @app.post("/admin/accounts/check", dependencies=[Depends(require_admin)])
    def check_account(payload: AccountCheckPayload) -> dict[str, Any]:
        raw = payload.input.strip()
        if not raw:
            raise HTTPException(status_code=400, detail="请输入文章链接或 __biz")

        biz: str | None = None
        suggested_name = ""

        if raw.startswith(("http://", "https://")):
            biz = extract_biz_from_url(raw)
            if not biz:
                try:
                    with httpx.Client(trust_env=False) as http_client:
                        resolved = resolve_account_from_url(raw, http_client)
                    biz = resolved["biz"]
                    if resolved["name"] != biz:
                        suggested_name = resolved["name"]
                except Exception as exc:
                    raise HTTPException(
                        status_code=422,
                        detail=(
                            "短链无法自动提取 __biz（可能被微信验证码拦截），"
                            f"请改贴含 __biz= 的长链或直接输入 __biz（{exc}）"
                        ),
                    ) from exc
        else:
            biz = raw

        try:
            biz_to_mp_wxs(biz)
            slug = biz_to_slug(biz)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=f"无效的 __biz：{exc}") from exc

        existing = db.get_account_by_biz(biz)
        if existing is not None:
            ok_articles = db.list_ok_articles(biz, limit=cfg.max_feed_items)
            existing_with_count = dict(existing)
            existing_with_count["article_count"] = len(ok_articles)
            return {
                "exists": True,
                "biz": biz,
                "slug": existing["slug"],
                "account": _format_account(existing_with_count),
            }

        return {
            "exists": False,
            "biz": biz,
            "slug": slug,
            "suggested_name": suggested_name,
            "feed_url": f"{cfg.normalized_feed_base_url}/feed/{slug}.xml",
        }

    @app.post("/admin/accounts", dependencies=[Depends(require_admin)])
    async def create_account(payload: AccountCreatePayload) -> dict[str, Any]:
        biz = payload.biz.strip()
        name = payload.name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="公众号名称不能为空")
        try:
            category = _normalize_category(payload.category)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        try:
            biz_to_mp_wxs(biz)
            slug = biz_to_slug(biz)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=f"无效的 __biz：{exc}") from exc

        existing = db.get_account_by_biz(biz)
        if existing is not None:
            ok_articles = db.list_ok_articles(biz, limit=cfg.max_feed_items)
            existing_with_count = dict(existing)
            existing_with_count["article_count"] = len(ok_articles)
            return {
                "created": False,
                "exists": True,
                "account": _format_account(existing_with_count),
                "opml_url": f"{cfg.normalized_feed_base_url}/opml.xml",
                "sync_result": None,
            }

        created_acc = db.upsert_account(biz=biz, slug=slug, name=name, category=category)
        sync_result: dict[str, Any] | None = None
        if payload.sync_now:
            sync_result = await _run_sync_locked(only_slug=slug)
        ok_articles = db.list_ok_articles(biz, limit=cfg.max_feed_items)
        created_acc["article_count"] = len(ok_articles)
        return {
            "created": True,
            "exists": False,
            "account": _format_account(created_acc),
            "opml_url": f"{cfg.normalized_feed_base_url}/opml.xml",
            "sync_result": sync_result,
        }

    @app.patch("/admin/accounts/{slug}", dependencies=[Depends(require_admin)])
    def update_account_endpoint(slug: str, payload: AccountUpdatePayload) -> dict[str, Any]:
        has_name = "name" in payload.model_fields_set
        has_interval = "sync_interval_hours" in payload.model_fields_set
        if not has_name and not has_interval:
            raise HTTPException(status_code=400, detail="请提供 name 或 sync_interval_hours")

        existing = db.get_account_by_slug(slug)
        if existing is None:
            raise HTTPException(status_code=404, detail="公众号不存在")

        # Validate all fields before writing to avoid partial updates on 400 errors.
        new_name: str | None = None
        if has_name:
            new_name = (payload.name or "").strip()
            if not new_name:
                raise HTTPException(status_code=400, detail="公众号名称不能为空")
            if len(new_name) > 80:
                raise HTTPException(status_code=400, detail="公众号名称不能超过 80 个字符")

        new_interval: float | None = None
        if has_interval and payload.sync_interval_hours is not None:
            new_interval = float(payload.sync_interval_hours)
            if not (0.5 <= new_interval <= 168.0):
                raise HTTPException(
                    status_code=400,
                    detail="sync_interval_hours 需在 0.5 到 168 小时之间，或传 null 恢复默认",
                )

        updated = existing
        if has_name:
            assert new_name is not None
            res = db.rename_account(existing["biz"], new_name)
            assert res is not None
            updated = res

        if has_interval:
            res = db.update_account_sync_interval(existing["biz"], new_interval)
            assert res is not None
            updated = res

        ok_articles = db.list_ok_articles(existing["biz"], limit=cfg.max_feed_items)
        return {"account": _format_account(_attach_article_stats(updated, ok_articles))}

    @app.delete("/admin/accounts/{slug}", dependencies=[Depends(require_admin)])
    def delete_account_endpoint(slug: str) -> dict[str, Any]:
        existing = db.get_account_by_slug(slug)
        if existing is None:
            raise HTTPException(status_code=404, detail="公众号不存在")
        db.delete_account(existing["biz"])
        return {"deleted": True, "slug": slug, "biz": existing["biz"]}

    @app.post("/admin/accounts/batch", dependencies=[Depends(require_admin)])
    async def batch_import_accounts(payload: AccountBatchImportPayload) -> dict[str, Any]:
        try:
            default_cat = _normalize_category(payload.default_category)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        entries = _parse_batch_entries(payload.lines, default_cat)
        if not entries:
            raise HTTPException(status_code=400, detail="请至少输入 1 条有效链接或 __biz")
        if len(entries) > MAX_BATCH_IMPORT_ITEMS:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"单次最多支持 {MAX_BATCH_IMPORT_ITEMS} 条，"
                    f"当前共 {len(entries)} 条，请分批提交"
                ),
            )

        results: list[dict[str, Any]] = []
        valid_accounts: list[dict[str, Any]] = []
        need_sync_bizs: list[str] = []
        seen_biz: set[str] = set()
        created_count = 0
        existed_count = 0
        error_count = 0

        with httpx.Client(trust_env=False) as http_client:
            for idx, entry in enumerate(entries, start=1):
                source = entry["source"]
                explicit_name = entry["name"]
                try:
                    row_cat = _normalize_category(entry["category"], default_cat)
                except ValueError as exc:
                    results.append(
                        {
                            "line": idx,
                            "input": source,
                            "status": "error",
                            "error": str(exc),
                        }
                    )
                    error_count += 1
                    continue

                biz: str | None = None
                resolved_name = explicit_name
                if source.startswith(("http://", "https://")):
                    biz = extract_biz_from_url(source)
                    if not biz:
                        try:
                            resolved = resolve_account_from_url(source, http_client)
                            biz = resolved["biz"]
                            if not resolved_name and resolved["name"] != biz:
                                resolved_name = resolved["name"]
                        except Exception as exc:
                            results.append(
                                {
                                    "line": idx,
                                    "input": source,
                                    "status": "error",
                                    "error": f"短链解析失败（可能遇验证码，请改用长链）：{exc}",
                                }
                            )
                            error_count += 1
                            continue
                else:
                    biz = source

                try:
                    biz_to_mp_wxs(biz)
                    slug = biz_to_slug(biz)
                except ValueError as exc:
                    results.append(
                        {
                            "line": idx,
                            "input": source,
                            "status": "error",
                            "error": f"无效的 __biz：{exc}",
                        }
                    )
                    error_count += 1
                    continue

                if biz in seen_biz:
                    results.append(
                        {
                            "line": idx,
                            "input": source,
                            "biz": biz,
                            "status": "duplicate_in_batch",
                            "error": None,
                        }
                    )
                    continue
                seen_biz.add(biz)

                existing = db.get_account_by_biz(biz)
                if existing is not None:
                    existed_count += 1
                    ok_articles = db.list_ok_articles(biz, limit=cfg.max_feed_items)
                    existing_with_count = _attach_article_stats(existing, ok_articles)
                    if existing_with_count["article_count"] == 0:
                        need_sync_bizs.append(biz)
                    valid_accounts.append(existing_with_count)
                    results.append(
                        {
                            "line": idx,
                            "input": source,
                            "status": "existed",
                            "account": _format_account(existing_with_count),
                        }
                    )
                    continue

                final_name = resolved_name or slug[:8]
                created_acc = db.upsert_account(
                    biz=biz, slug=slug, name=final_name, category=row_cat
                )
                created_acc["article_count"] = 0
                created_count += 1
                need_sync_bizs.append(biz)
                valid_accounts.append(created_acc)
                results.append(
                    {
                        "line": idx,
                        "input": source,
                        "status": "created",
                        "account": _format_account(created_acc),
                    }
                )

        queued_sync_count = 0
        if payload.auto_sync and len(results) > 1 and need_sync_bizs:
            queued_sync_count = _enqueue_bg_sync(need_sync_bizs)

        eff = _effective_settings(cfg, db)
        batch_opml = (
            render_opml(
                valid_accounts,
                base_url=eff.normalized_feed_base_url,
                title_prefix=eff.feed_title_prefix,
            )
            if valid_accounts
            else ""
        )
        return {
            "total": len(entries),
            "created_count": created_count,
            "existed_count": existed_count,
            "error_count": error_count,
            "queued_sync_count": queued_sync_count,
            "results": results,
            "batch_opml_xml": batch_opml,
            "opml_url": f"{cfg.normalized_feed_base_url}/opml.xml",
        }

    def _runtime_settings_payload() -> dict[str, Any]:
        eff = _effective_settings(cfg, db)
        quiet = eff.parsed_quiet_hours()
        in_quiet = bool(
            quiet is not None and _is_in_quiet_hours(datetime.now(TZ_SHANGHAI), quiet)
        )
        last_sync_raw = db.get_state("last_sync_at")
        return {
            "sync_interval_hours": eff.sync_interval_hours,
            "quiet_hours": eff.quiet_hours,
            "feed_title_prefix": eff.feed_title_prefix,
            "scheduler_enabled": bool(cfg.enable_scheduler),
            "in_quiet_hours": in_quiet,
            "last_sync_at": int(last_sync_raw) if last_sync_raw else None,
            "bg_sync_pending": len(bg_state["pending"]) + int(bg_state["in_flight"]),
        }

    @app.get("/admin/settings", dependencies=[Depends(require_admin)])
    def get_admin_settings() -> dict[str, Any]:
        return _runtime_settings_payload()

    @app.put("/admin/settings", dependencies=[Depends(require_admin)])
    async def update_admin_settings(payload: RuntimeSettingsPayload) -> dict[str, Any]:
        interval = float(payload.sync_interval_hours)
        if not (0.5 <= interval <= 168.0):
            raise HTTPException(
                status_code=400,
                detail="默认抓取间隔需在 0.5 到 168 小时之间",
            )
        quiet_str = payload.quiet_hours.strip()
        if quiet_str:
            try:
                cfg.model_copy(update={"quiet_hours": quiet_str}).parsed_quiet_hours()
            except ValueError as exc:
                raise HTTPException(
                    status_code=400,
                    detail="静默时段格式无效，请使用 HH:MM-HH:MM（如 00:30-07:30）或留空",
                ) from exc
        prefix = payload.feed_title_prefix
        if len(prefix) > 40 or any(ord(ch) < 32 for ch in prefix):
            raise HTTPException(
                status_code=400,
                detail="RSS 标题前缀不能超过 40 个字符，且不能包含控制字符",
            )

        db.set_runtime_settings(
            {
                "sync_interval_hours": interval,
                "quiet_hours": quiet_str,
                "feed_title_prefix": prefix,
            }
        )
        reload_event.set()
        return _runtime_settings_payload()

    @app.get("/admin/auth/status", dependencies=[Depends(require_admin)])
    def get_auth_status() -> dict[str, Any]:
        auth = db.get_auth()
        parsed = parse_cookie_string(auth["cookie"])
        return {
            "status": auth["status"],
            "cookie_length": len(auth["cookie"]),
            "has_wr_vid": "wr_vid" in parsed,
            "has_wr_skey": "wr_skey" in parsed,
            "has_wr_rt": "wr_rt" in parsed,
            "updated_at": auth["updated_at"],
            "last_error": auth["last_error"],
        }

    @app.post("/admin/auth", dependencies=[Depends(require_admin)])
    def update_auth(payload: AuthUpdatePayload) -> dict[str, Any]:
        cleaned = sanitize_cookie_header(payload.cookie)
        if not cleaned:
            raise HTTPException(status_code=400, detail="cookie must be non-empty")
        lowered = cleaned.lower()
        if "uv run " in lowered or "pbpaste" in lowered:
            raise HTTPException(
                status_code=400,
                detail="输入内容看起来像终端命令而不是 Cookie，请重新复制请求头中的 Cookie",
            )
        db.set_auth(cleaned)
        parsed = parse_cookie_string(cleaned)
        return {
            "status": "ok",
            "cookie_length": len(cleaned),
            "has_wr_vid": "wr_vid" in parsed,
            "has_wr_skey": "wr_skey" in parsed,
            "has_wr_rt": "wr_rt" in parsed,
        }

    @app.post("/admin/auth/refresh", dependencies=[Depends(require_admin)])
    async def refresh_auth() -> dict[str, Any]:
        auth = db.get_auth()
        if auth["status"] == "unconfigured":
            raise HTTPException(status_code=400, detail="尚未配置微信读书 Cookie")
        try:
            with WeReadClient() as client:
                _, updated_keys = await asyncio.to_thread(
                    client.refresh_session,
                    cookie=auth["cookie"],
                    on_cookie_updated=db.update_auth_cookie,
                )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"续期失败：{exc}") from exc
        return {"status": "ok", "refreshed_keys": updated_keys}

    @app.post("/admin/sync", dependencies=[Depends(require_admin)])
    async def trigger_sync(slug: str | None = None) -> dict[str, Any]:
        return await _run_sync_locked(only_slug=slug)

    return app
