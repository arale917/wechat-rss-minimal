from __future__ import annotations

import json
import logging
import random
import time
from datetime import datetime
from typing import Any

from wechat_rss_minimal.cleaner import ArticleFetchError, extract_and_clean_article
from wechat_rss_minimal.config import TZ_SHANGHAI, Settings
from wechat_rss_minimal.db import Database
from wechat_rss_minimal.rss import make_stable_guid
from wechat_rss_minimal.url_utils import biz_to_mp_wxs, biz_to_slug, normalize_wechat_url
from wechat_rss_minimal.weread_client import (
    AuthExpiredError,
    RateLimitError,
    WeReadClient,
)

logger = logging.getLogger(__name__)


def _sleep_random(min_s: float, max_s: float) -> None:
    if max_s <= 0:
        return
    lo = max(0.0, min(min_s, max_s))
    hi = max(lo, max_s)
    delay = random.uniform(lo, hi)
    if delay > 0:
        time.sleep(delay)


def _format_lag(seconds: int) -> str:
    sec = max(0, int(seconds))
    if sec < 60:
        return f"{sec}s"
    mins, _ = divmod(sec, 60)
    if mins < 60:
        return f"{mins}m"
    hours, rem_mins = divmod(mins, 60)
    if hours < 24:
        return f"{hours}h{rem_mins}m" if rem_mins else f"{hours}h"
    days, rem_hours = divmod(hours, 24)
    return f"{days}d{rem_hours}h" if rem_hours else f"{days}d"


def _fmt_shanghai(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=TZ_SHANGHAI).strftime("%Y-%m-%d %H:%M")


def _format_interval_label(account: dict[str, Any], settings: Settings) -> str:
    custom = account.get("sync_interval_hours")
    if custom is not None:
        return f"{float(custom):g}h(custom)"
    return f"{float(settings.sync_interval_hours):g}h(default)"


def _extract_ts(mapping: dict[str, Any], *keys: str) -> int | None:
    for key in keys:
        val = mapping.get(key)
        if val is None or isinstance(val, bool):
            continue
        if isinstance(val, (int, float)) and int(val) > 1_000_000_000:
            return int(val)
        if isinstance(val, str) and val.strip().isdigit() and int(val.strip()) > 1_000_000_000:
            return int(val.strip())
    return None


def sync_account(
    db: Database,
    weread_client: WeReadClient,
    account: dict[str, Any],
    settings: Settings,
    *,
    cookie_holder: dict[str, str],
) -> dict[str, Any]:
    """Sync one account via WeRead Cover incremental API.

    Lets AuthExpiredError / RateLimitError propagate to abort the cycle loudly.
    """
    biz = account["biz"]
    name = account["name"]
    prev_last_synced_at = account.get("last_synced_at")
    prev_last_error = account.get("last_error")
    book_id = biz_to_mp_wxs(biz)
    logger.info("Syncing account %s (%s -> %s)", name, biz, book_id)

    def _on_cookie_updated(new_cookie: str) -> None:
        cookie_holder["cookie"] = new_cookie
        db.update_auth_cookie(new_cookie)

    cover = weread_client.fetch_mp_cover(
        cookie=cookie_holder["cookie"],
        book_id=book_id,
        on_cookie_updated=_on_cookie_updated,
    )

    slug = str(account.get("slug") or biz_to_slug(biz))
    cover_name = str(cover.get("name") or "").strip()
    if cover_name and (
        name == biz
        or name == slug
        or name == slug[:8]
        or name.startswith("公众号_")
    ):
        db.rename_account(biz, cover_name)
        name = cover_name

    review_id = str(cover.get("reviewId") or cover.get("review_id") or "").strip()
    if not review_id:
        msg = "No latest article returned by WeRead cover API"
        logger.warning("[%s] %s (bookId=%s)", name, msg, book_id)
        db.mark_account_synced(biz, error=msg)
        return {
            "biz": biz,
            "name": name,
            "fetched": 0,
            "skipped": 0,
            "failed": 0,
            "note": "no_cover_article",
        }

    title = str(cover.get("title") or "").strip() or "(untitled)"
    guid = make_stable_guid(biz, "", review_id)

    raw_cover_url = str(
        cover.get("url") or cover.get("articleUrl") or cover.get("link") or ""
    ).strip()
    check_url = guid
    if raw_cover_url.startswith(("http://", "https://")):
        try:
            check_url = normalize_wechat_url(raw_cover_url)
        except ValueError:
            check_url = guid

    if db.get_article_status(guid, check_url) == "ok":
        db.mark_account_synced(biz, error=None)
        return {"biz": biz, "name": name, "fetched": 0, "skipped": 1, "failed": 0}

    _sleep_random(settings.article_delay_min, settings.article_delay_max)

    fetched_ok = 0
    failed = 0
    raw_meta_json = json.dumps(cover, ensure_ascii=False)
    author = str(cover.get("author") or cover.get("author_name") or "").strip() or name
    cover_ts = _extract_ts(cover, "createTime", "create_time", "publishTime")

    try:
        content = weread_client.fetch_mp_content(
            cookie=cookie_holder["cookie"],
            review_id=review_id,
            on_cookie_updated=_on_cookie_updated,
        )
        canonical_url = weread_client.resolve_canonical_url(
            cover=cover,
            content=content,
            review_id=review_id,
        )
        published_at = cover_ts or content.get("publish_time")
        has_real_pub_time = published_at is not None
        fetched_at = int(time.time())
        if published_at is None:
            published_at = fetched_at
            logger.warning(
                "[%s] %s missing publish_time; falling back to fetch time %d",
                name,
                title,
                published_at,
            )

        raw_meta_json = json.dumps(
            {"cover": cover, "content_meta": content.get("meta") or {}},
            ensure_ascii=False,
        )
        cover_url = str(cover.get("pic") or "").strip() or None
        raw_content_html, clean_html = extract_and_clean_article(
            content["html"],
            allow_fragment=(content["content_type"] == "json"),
            cover_url=cover_url,
        )
        db.upsert_article(
            biz=biz,
            guid=guid,
            canonical_url=canonical_url,
            title=title,
            author=author,
            published_at=published_at,
            raw_meta_json=raw_meta_json,
            raw_html=raw_content_html,
            clean_html=clean_html,
            fetch_status="ok",
            fetch_error=None,
        )
        fetched_ok = 1
        interval_label = _format_interval_label(account, settings)
        if has_real_pub_time:
            lag_s = max(0, fetched_at - published_at)
            lag_note = _format_lag(lag_s)
            if (
                not prev_last_error
                and prev_last_synced_at is not None
                and int(prev_last_synced_at) > published_at
            ):
                min_weread_lag_s = min(int(prev_last_synced_at), fetched_at) - published_at
                lag_note = f"{lag_note} (weread_lag>={_format_lag(min_weread_lag_s)})"
            logger.info(
                "Saved article: [%s] %s | pub=%s fetched=%s lag=%s interval=%s",
                name,
                title,
                _fmt_shanghai(published_at),
                _fmt_shanghai(fetched_at),
                lag_note,
                interval_label,
            )
        else:
            logger.info(
                "Saved article: [%s] %s | pub=unknown fetched=%s lag=unknown interval=%s",
                name,
                title,
                _fmt_shanghai(fetched_at),
                interval_label,
            )
    except (AuthExpiredError, RateLimitError):
        raise
    except ArticleFetchError as exc:
        logger.warning("Article clean/fetch error [%s] %s: %s", name, title, exc)
        fallback_url = weread_client.resolve_canonical_url(
            cover=cover,
            content={"url": None, "html": ""},
            review_id=review_id,
        )
        db.upsert_article(
            biz=biz,
            guid=guid,
            canonical_url=fallback_url,
            title=title,
            author=author,
            published_at=cover_ts or int(time.time()),
            raw_meta_json=raw_meta_json,
            raw_html="",
            clean_html="",
            fetch_status="failed",
            fetch_error=str(exc),
        )
        failed = 1
    except Exception as exc:
        logger.exception("Unexpected error fetching [%s] reviewId=%s", name, review_id)
        fallback_url = weread_client.resolve_canonical_url(
            cover=cover,
            content={"url": None, "html": ""},
            review_id=review_id,
        )
        db.upsert_article(
            biz=biz,
            guid=guid,
            canonical_url=fallback_url,
            title=title,
            author=author,
            published_at=cover_ts or int(time.time()),
            raw_meta_json=raw_meta_json,
            raw_html="",
            clean_html="",
            fetch_status="failed",
            fetch_error=str(exc),
        )
        failed = 1

    db.mark_account_synced(biz, error=None)
    return {"biz": biz, "name": name, "fetched": fetched_ok, "skipped": 0, "failed": failed}


def sync_all(
    db: Database,
    weread_client: WeReadClient,
    settings: Settings,
    *,
    only_slug: str | None = None,
    only_bizs: set[str] | None = None,
) -> dict[str, Any]:
    """Run one sync cycle across enabled accounts with fail-loudly circuit breaking."""
    auth = db.get_auth()
    if auth["status"] == "unconfigured":
        msg = "WeRead cookie not configured. Run `wechat-rss auth set` first."
        logger.warning(msg)
        return {"status": "unconfigured", "error": msg, "accounts": []}

    if only_slug:
        acc = db.get_account_by_slug(only_slug)
        if acc is None:
            raise ValueError(f"Account slug not found: {only_slug}")
        accounts = [acc]
    else:
        accounts = db.list_accounts(enabled_only=True)
        if only_bizs is not None:
            accounts = [acc for acc in accounts if acc["biz"] in only_bizs]

    if len(accounts) > 1:
        random.shuffle(accounts)

    cookie_holder = {"cookie": auth["cookie"]}
    results: list[dict[str, Any]] = []
    aborted_reason: str | None = None
    final_status = "ok"

    long_pause_enabled = (
        settings.long_pause_max > 0
        and settings.long_pause_every_max > 0
        and settings.long_pause_every_min > 0
    )
    lo_n = min(settings.long_pause_every_min, settings.long_pause_every_max)
    hi_n = max(settings.long_pause_every_min, settings.long_pause_every_max)
    next_long_pause_at = random.randint(lo_n, hi_n) if long_pause_enabled else 0

    for i, acc in enumerate(accounts):
        if i > 0:
            if long_pause_enabled and i == next_long_pause_at:
                logger.info("Taking a human-like pause after %d accounts", i)
                _sleep_random(settings.long_pause_min, settings.long_pause_max)
                next_long_pause_at += random.randint(lo_n, hi_n)
            else:
                _sleep_random(settings.request_delay_min, settings.request_delay_max)
        try:
            res = sync_account(
                db,
                weread_client,
                acc,
                settings,
                cookie_holder=cookie_holder,
            )
            results.append(res)
        except AuthExpiredError as exc:
            logger.error("Auth expired — aborting sync cycle immediately: %s", exc)
            db.set_auth_status("expired", str(exc))
            db.mark_account_synced(acc["biz"], error=str(exc))
            aborted_reason = str(exc)
            final_status = "expired"
            break
        except RateLimitError as exc:
            logger.error("Rate limited — aborting sync cycle immediately: %s", exc)
            db.set_auth_status("rate_limited", str(exc))
            db.mark_account_synced(acc["biz"], error=str(exc))
            aborted_reason = str(exc)
            final_status = "rate_limited"
            break
        except Exception as exc:
            logger.exception("Failed syncing account %s", acc["name"])
            db.mark_account_synced(acc["biz"], error=str(exc))
            results.append({"biz": acc["biz"], "name": acc["name"], "error": str(exc)})

    if final_status == "ok":
        db.set_auth_status("ok", None)
    db.set_last_sync_at()

    return {
        "status": final_status,
        "error": aborted_reason,
        "accounts": results,
    }
