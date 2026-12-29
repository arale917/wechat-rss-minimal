from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from typing import Any

import httpx

from wechat_rss_minimal.cleaner import ArticleFetchError, extract_and_clean_article
from wechat_rss_minimal.url_utils import (
    biz_to_mp_wxs,
    extract_article_url_from_html,
    extract_meta_from_article_html,
    normalize_wechat_url,
)

logger = logging.getLogger(__name__)

WEREAD_COVER_URL = "https://weread.qq.com/api/mp/cover"
WEREAD_CONTENT_URL = "https://weread.qq.com/web/mp/content"
WEREAD_RENEWAL_URL = "https://weread.qq.com/web/shelf"

DESKTOP_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

AUTH_EXPIRED_CODES = {-2012, -2010}
RATE_LIMIT_CODES = {-2041, -2013}

_EXPIRED_SENTINELS = {"", "expired", "deleted"}
_SHORT_ID_RE = re.compile(r"^[A-Za-z0-9_~-]{16,32}$")
_LARGE_TEXT_KEYS = {"content", "html", "body", "rawHtml", "raw_html"}


class WeChatAPIError(Exception):
    """Base error for WeRead backend API failures."""


class AuthExpiredError(WeChatAPIError):
    """Raised when WeRead Cookie/session is invalid or expired."""


class RateLimitError(WeChatAPIError):
    """Raised when WeRead triggers rate limiting or risk control."""


def sanitize_cookie_header(cookie: str) -> str:
    """Normalize a raw Cookie header string without logging its value."""
    clean = " ".join(cookie.splitlines()).strip()
    if clean.lower().startswith("cookie:"):
        clean = clean.split(":", 1)[1].strip()
    return clean


def parse_cookie_string(cookie: str) -> dict[str, str]:
    """Parse a Cookie header string into an ordered dict."""
    result: dict[str, str] = {}
    cleaned = sanitize_cookie_header(cookie)
    for part in cleaned.split(";"):
        item = part.strip()
        if not item or "=" not in item:
            continue
        name, val = item.split("=", 1)
        key = name.strip()
        if key:
            result[key] = val.strip()
    return result


def format_cookie_string(cookies: dict[str, str]) -> str:
    """Serialize an ordered cookie dict back into a Cookie header string."""
    return "; ".join(f"{k}={v}" for k, v in cookies.items())


def merge_set_cookies(
    current_cookie: str,
    responses: list[httpx.Response],
) -> tuple[str, list[str]]:
    """Merge non-expired Set-Cookie updates from HTTP responses into current_cookie.

    Returns (updated_cookie_string, updated_key_names).
    """
    merged = parse_cookie_string(current_cookie)
    updated_keys: list[str] = []

    for resp in responses:
        for header_val in resp.headers.get_list("set-cookie"):
            first_pair = header_val.split(";", 1)[0].strip()
            if "=" not in first_pair:
                continue
            name, raw_val = first_pair.split("=", 1)
            key = name.strip()
            val = raw_val.strip()
            if not key or val.lower() in _EXPIRED_SENTINELS:
                continue
            if merged.get(key) != val:
                merged[key] = val
                if key not in updated_keys:
                    updated_keys.append(key)

    return format_cookie_string(merged), updated_keys


def _coerce_timestamp(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        ts = int(value)
        return ts if ts > 1_000_000_000 else None
    if isinstance(value, str) and value.strip().isdigit():
        ts = int(value.strip())
        return ts if ts > 1_000_000_000 else None
    return None


def _summarize_meta_keys(data: dict[str, Any]) -> dict[str, Any]:
    """Copy JSON dict without huge HTML body fields for safe logging/metadata."""
    summary: dict[str, Any] = {}
    for k, v in data.items():
        if k in _LARGE_TEXT_KEYS and isinstance(v, str) and len(v) > 200:
            summary[k] = f"<str len={len(v)}>"
        elif isinstance(v, dict):
            summary[k] = _summarize_meta_keys(v)
        else:
            summary[k] = v
    return summary


class WeReadClient:
    def __init__(
        self,
        client: httpx.Client | None = None,
        timeout: float = 20.0,
        *,
        max_transport_retries: int = 2,
        retry_backoff_base: float = 2.0,
    ) -> None:
        self._owns_client = client is None
        self._max_transport_retries = max(0, int(max_transport_retries))
        self._retry_backoff_base = max(0.0, float(retry_backoff_base))
        self._client = client or httpx.Client(
            timeout=timeout,
            follow_redirects=True,
            trust_env=False,
        )

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> WeReadClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    @staticmethod
    def _build_headers(cookie: str, accept: str) -> httpx.Headers:
        clean_cookie = sanitize_cookie_header(cookie)
        return httpx.Headers(
            {
                "User-Agent": DESKTOP_UA,
                "Cookie": clean_cookie,
                "Referer": "https://weread.qq.com/",
                "Origin": "https://weread.qq.com",
                "Accept": accept,
                "Accept-Language": "zh-CN,zh;q=0.9",
            },
            encoding="utf-8",
        )

    @staticmethod
    def _apply_set_cookies(
        cookie: str,
        resp: httpx.Response,
        on_cookie_updated: Callable[[str], None] | None,
    ) -> tuple[str, list[str]]:
        responses = list(resp.history) + [resp]
        new_cookie, updated_keys = merge_set_cookies(cookie, responses)
        if updated_keys:
            logger.info("WeRead refreshed cookie keys: %s", ", ".join(updated_keys))
            if on_cookie_updated is not None:
                on_cookie_updated(new_cookie)
        return new_cookie, updated_keys

    @staticmethod
    def _check_json_error(data: dict[str, Any], endpoint: str) -> None:
        raw_code = data.get("errCode") if "errCode" in data else data.get("errcode")
        if raw_code is None:
            return
        try:
            errcode = int(raw_code)
        except (TypeError, ValueError):
            return
        if errcode == 0:
            return

        errmsg = str(data.get("errMsg") or data.get("errmsg") or "")
        err_lower = errmsg.lower()

        if errcode in AUTH_EXPIRED_CODES:
            raise AuthExpiredError(
                f"WeRead auth expired on {endpoint} (errCode={errcode}, errMsg={errmsg})"
            )
        if errcode in RATE_LIMIT_CODES or any(
            k in err_lower for k in ("freq", "limit", "频繁")
        ):
            raise RateLimitError(
                f"WeRead rate limited on {endpoint} (errCode={errcode}, errMsg={errmsg})"
            )
        raise WeChatAPIError(f"WeRead {endpoint} error (errCode={errcode}, errMsg={errmsg})")

    def _get_with_retry(
        self,
        url: str,
        *,
        headers: httpx.Headers,
        params: dict[str, str] | None = None,
        endpoint: str,
    ) -> httpx.Response:
        """Execute GET with bounded backoff retry on transient transport/DNS errors only."""
        attempt = 0
        while True:
            try:
                return self._client.get(url, headers=headers, params=params)
            except httpx.TransportError as exc:
                if attempt >= self._max_transport_retries:
                    raise
                delay = self._retry_backoff_base * (2**attempt)
                attempt += 1
                logger.warning(
                    "WeRead transport error on %s (%s); retrying %d/%d in %.1fs",
                    endpoint,
                    exc,
                    attempt,
                    self._max_transport_retries,
                    delay,
                )
                if delay > 0:
                    time.sleep(delay)

    def refresh_session(
        self,
        *,
        cookie: str,
        on_cookie_updated: Callable[[str], None] | None = None,
    ) -> tuple[str, list[str]]:
        """Hit the lightweight shelf page to pick up refreshed Set-Cookie headers."""
        headers = self._build_headers(cookie, accept="text/html,application/xhtml+xml,*/*;q=0.8")
        resp = self._get_with_retry(
            WEREAD_RENEWAL_URL,
            headers=headers,
            endpoint="/web/shelf",
        )
        if resp.status_code == 429:
            raise RateLimitError("WeRead rate limited on /web/shelf (HTTP 429)")
        new_cookie, updated_keys = self._apply_set_cookies(cookie, resp, on_cookie_updated)
        return new_cookie, updated_keys

    def _request_with_renewal(
        self,
        url: str,
        *,
        params: dict[str, str],
        cookie: str,
        accept: str,
        endpoint: str,
        on_cookie_updated: Callable[[str], None] | None = None,
    ) -> tuple[httpx.Response, str]:
        current_cookie = sanitize_cookie_header(cookie)
        tried_renewal = False

        while True:
            headers = self._build_headers(current_cookie, accept=accept)
            resp = self._get_with_retry(
                url,
                headers=headers,
                params=params,
                endpoint=endpoint,
            )
            current_cookie, _ = self._apply_set_cookies(current_cookie, resp, on_cookie_updated)

            if resp.status_code == 429:
                raise RateLimitError(f"WeRead rate limited on {endpoint} (HTTP 429)")

            auth_hit = resp.status_code == 401
            if not auth_hit:
                ctype = resp.headers.get("content-type", "").lower()
                stripped = resp.text.lstrip()
                if "json" in ctype or stripped.startswith("{"):
                    try:
                        payload = resp.json()
                    except ValueError:
                        payload = None
                    if isinstance(payload, dict):
                        raw_code = (
                            payload.get("errCode")
                            if "errCode" in payload
                            else payload.get("errcode")
                        )
                        try:
                            if raw_code is not None and int(raw_code) in AUTH_EXPIRED_CODES:
                                auth_hit = True
                        except (TypeError, ValueError):
                            pass

            if auth_hit:
                if not tried_renewal:
                    tried_renewal = True
                    logger.info(
                        "WeRead auth error on %s; attempting one session refresh", endpoint
                    )
                    refreshed_cookie, updated_keys = self.refresh_session(
                        cookie=current_cookie,
                        on_cookie_updated=on_cookie_updated,
                    )
                    if updated_keys:
                        current_cookie = refreshed_cookie
                        continue
                raise AuthExpiredError(
                    f"WeRead auth expired on {endpoint} (HTTP {resp.status_code})"
                )

            resp.raise_for_status()
            return resp, current_cookie

    def fetch_mp_cover(
        self,
        *,
        cookie: str,
        book_id: str,
        on_cookie_updated: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        """Fetch the latest article cover metadata for a WeRead MP_WXS_* bookId."""
        resp, _ = self._request_with_renewal(
            WEREAD_COVER_URL,
            params={"bookId": book_id},
            cookie=cookie,
            accept="application/json, text/plain, */*",
            endpoint="/api/mp/cover",
            on_cookie_updated=on_cookie_updated,
        )
        try:
            data = resp.json()
        except ValueError as exc:
            preview = resp.text[:200]
            if any(m in preview.lower() for m in ("login", "qrcode", "扫码")):
                raise AuthExpiredError(
                    "WeRead /api/mp/cover returned HTML login page instead of JSON"
                ) from exc
            raise WeChatAPIError(
                f"Non-JSON response from WeRead /api/mp/cover: {preview}"
            ) from exc

        if not isinstance(data, dict):
            raise WeChatAPIError("Unexpected non-object JSON from WeRead /api/mp/cover")

        self._check_json_error(data, "/api/mp/cover")
        return data

    def fetch_mp_content(
        self,
        *,
        cookie: str,
        review_id: str,
        on_cookie_updated: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        """Fetch article content from WeRead /web/mp/content (supports JSON or raw HTML)."""
        resp, _ = self._request_with_renewal(
            WEREAD_CONTENT_URL,
            params={"reviewId": review_id},
            cookie=cookie,
            accept="text/html,application/json;q=0.9,*/*;q=0.8",
            endpoint="/web/mp/content",
            on_cookie_updated=on_cookie_updated,
        )
        ctype = resp.headers.get("content-type", "").lower()
        text = resp.text
        stripped = text.lstrip()

        if "json" in ctype or stripped.startswith("{"):
            try:
                data = resp.json()
            except ValueError as exc:
                raise WeChatAPIError(
                    f"Invalid JSON from WeRead /web/mp/content: {text[:200]}"
                ) from exc
            if not isinstance(data, dict):
                raise WeChatAPIError("Unexpected non-object JSON from WeRead /web/mp/content")

            self._check_json_error(data, "/web/mp/content")
            nested = data.get("data") if isinstance(data.get("data"), dict) else {}
            html = str(
                data.get("content")
                or data.get("html")
                or nested.get("content")
                or nested.get("html")
                or ""
            )
            url = (
                data.get("url")
                or data.get("articleUrl")
                or data.get("link")
                or nested.get("url")
                or nested.get("articleUrl")
                or nested.get("link")
            )
            publish_time = (
                _coerce_timestamp(data.get("createTime"))
                or _coerce_timestamp(data.get("publishTime"))
                or _coerce_timestamp(data.get("time"))
                or _coerce_timestamp(nested.get("createTime"))
                or _coerce_timestamp(nested.get("publishTime"))
            )
            if publish_time is None and html:
                publish_time = extract_meta_from_article_html(html)["publish_time"]
            return {
                "content_type": "json",
                "html": html,
                "meta": _summarize_meta_keys(data),
                "url": str(url).strip() if url else None,
                "publish_time": publish_time,
            }

        meta = extract_meta_from_article_html(text)
        url = extract_article_url_from_html(text)
        return {
            "content_type": "html",
            "html": text,
            "meta": meta,
            "url": url,
            "publish_time": meta["publish_time"],
        }

    @staticmethod
    def resolve_canonical_url(
        *,
        cover: dict[str, Any],
        content: dict[str, Any],
        review_id: str,
    ) -> str:
        """Resolve canonical mp.weixin.qq.com article URL with safe fallbacks."""
        for candidate in (
            cover.get("url"),
            cover.get("articleUrl"),
            cover.get("link"),
            content.get("url"),
        ):
            if candidate and str(candidate).strip().startswith(("http://", "https://")):
                return normalize_wechat_url(str(candidate))

        extracted = extract_article_url_from_html(content.get("html", ""))
        if extracted:
            return extracted

        if _SHORT_ID_RE.match(review_id) and not review_id.startswith("MP_WXS_"):
            return f"https://mp.weixin.qq.com/s/{review_id.replace('~', '_')}"

        logger.warning(
            "Could not resolve mp.weixin.qq.com URL for reviewId=%s; falling back to WeRead URL",
            review_id,
        )
        return f"https://weread.qq.com/web/mp/content?reviewId={review_id}"

    def probe_account(
        self,
        *,
        cookie: str,
        biz: str,
        delay_seconds: float = 2.0,
        on_cookie_updated: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        """Run a single diagnostic probe for one account without exposing credentials."""
        book_id = biz_to_mp_wxs(biz)
        current_cookie = sanitize_cookie_header(cookie)
        refreshed_keys: list[str] = []

        def _track_cookie(new_cookie: str) -> None:
            nonlocal current_cookie
            old_map = parse_cookie_string(current_cookie)
            new_map = parse_cookie_string(new_cookie)
            for k, v in new_map.items():
                if old_map.get(k) != v and k not in refreshed_keys:
                    refreshed_keys.append(k)
            current_cookie = new_cookie
            if on_cookie_updated is not None:
                on_cookie_updated(new_cookie)

        cover = self.fetch_mp_cover(
            cookie=current_cookie,
            book_id=book_id,
            on_cookie_updated=_track_cookie,
        )
        review_id = str(cover.get("reviewId") or cover.get("review_id") or "").strip()

        report: dict[str, Any] = {
            "biz": biz,
            "book_id": book_id,
            "cover_keys": sorted(cover.keys()),
            "review_id": review_id or None,
            "title": cover.get("title"),
            "cover_url_field": (
                cover.get("url") or cover.get("articleUrl") or cover.get("link")
            ),
            "cover_create_time_field": (
                cover.get("createTime") or cover.get("create_time") or cover.get("publishTime")
            ),
            "refreshed_cookie_keys": refreshed_keys,
        }

        if not review_id:
            report["note"] = "cover response did not include reviewId"
            return report

        if delay_seconds > 0:
            time.sleep(delay_seconds)

        content = self.fetch_mp_content(
            cookie=current_cookie,
            review_id=review_id,
            on_cookie_updated=_track_cookie,
        )
        html = content["html"]
        has_js_content = "js_content" in html or "rich_media_content" in html
        clean_ok = False
        clean_error: str | None = None
        text_preview = ""
        try:
            _, clean_html = extract_and_clean_article(
                html,
                allow_fragment=(content["content_type"] == "json"),
            )
            clean_ok = True
            text_preview = re.sub(r"<[^>]+>", " ", clean_html)
            text_preview = re.sub(r"\s+", " ", text_preview).strip()[:120]
        except ArticleFetchError as exc:
            clean_error = str(exc)

        resolved_url = self.resolve_canonical_url(
            cover=cover,
            content=content,
            review_id=review_id,
        )
        report.update(
            {
                "content_type": content["content_type"],
                "content_meta_keys": sorted(content["meta"].keys())
                if isinstance(content["meta"], dict)
                else [],
                "html_length": len(html),
                "has_js_content": has_js_content,
                "clean_ok": clean_ok,
                "clean_error": clean_error,
                "text_preview": text_preview,
                "resolved_canonical_url": resolved_url,
                "extracted_publish_time": content["publish_time"],
                "refreshed_cookie_keys": refreshed_keys,
            }
        )
        return report
