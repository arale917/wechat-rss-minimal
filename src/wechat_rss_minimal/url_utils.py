from __future__ import annotations

import base64
import html as html_lib
import re
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit

import httpx

WECHAT_HOSTS = {"mp.weixin.qq.com"}
LONG_URL_ALLOWED_PARAMS = ("__biz", "mid", "idx", "sn")

MOBILE_WECHAT_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 "
    "Mobile/15E148 Safari/604.1 MicroMessenger/8.0.49(0x18003130)"
)

_BIZ_PATTERNS = (
    re.compile(r'var\s+biz\s*=\s*["\']([^"\']+)["\']'),
    re.compile(r'msg_biz\s*[:=]\s*["\']([^"\']+)["\']'),
    re.compile(r'__biz=([A-Za-z0-9+/=%]+)'),
)

_NICKNAME_PATTERNS = (
    re.compile(r'var\s+nickname\s*=\s*htmlDecode\(\s*["\']([^"\']+)["\']\s*\)'),
    re.compile(r'var\s+nickname\s*=\s*["\']([^"\']+)["\']'),
    re.compile(r'class=["\']profile_nickname["\'][^>]*>\s*([^<]+?)\s*<'),
    re.compile(r'id=["\']js_name["\'][^>]*>\s*([^<]+?)\s*<'),
)

_CT_PATTERNS = (
    re.compile(r'var\s+ct\s*=\s*["\']?(\d{9,11})["\']?'),
    re.compile(r'create_time\s*[:=]\s*["\']?(\d{9,11})["\']?'),
)

_MSG_LINK_PATTERNS = (
    re.compile(r'var\s+msg_link\s*=\s*["\']([^"\']+)["\']'),
    re.compile(r'<meta[^>]+property=["\']og:url["\'][^>]+content=["\']([^"\']+)["\']', re.I),
    re.compile(r'(https?://mp\.weixin\.qq\.com/s(?:/[A-Za-z0-9_-]+|\?[^\s"\'<>]+))'),
)


def normalize_wechat_url(url: str) -> str:
    """Normalize a WeChat article URL into its canonical form for deduplication.

    - Short URL: https://mp.weixin.qq.com/s/<id> (query and fragment stripped)
    - Long URL:  https://mp.weixin.qq.com/s?__biz=...&mid=...&idx=...&sn=...
    """
    raw = url.strip()
    if not raw:
        raise ValueError("Empty URL")

    parts = urlsplit(raw)
    if parts.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme: {parts.scheme}")

    host = parts.netloc.lower()
    path = parts.path.rstrip("/") if parts.path != "/" else parts.path

    if host in WECHAT_HOSTS:
        # Short article URL: /s/<short_id>
        if path.startswith("/s/") and len(path) > 3:
            return urlunsplit(("https", "mp.weixin.qq.com", path, "", ""))

        # Long article URL: /s?__biz=...&mid=...&idx=...&sn=...
        if path == "/s":
            qs = parse_qs(parts.query, keep_blank_values=False)
            kept = []
            for key in LONG_URL_ALLOWED_PARAMS:
                vals = qs.get(key)
                if vals and vals[0]:
                    kept.append((key, vals[0]))
            query = urlencode(kept) if kept else ""
            return urlunsplit(("https", "mp.weixin.qq.com", "/s", query, ""))

    return urlunsplit(("https", host, path, parts.query, ""))


def biz_to_slug(biz: str) -> str:
    """Convert a WeChat __biz/fakeid into a URL-safe slug."""
    cleaned = biz.strip().rstrip("=")
    slug = cleaned.replace("+", "-").replace("/", "_")
    slug = re.sub(r"[^A-Za-z0-9_-]", "", slug)
    if not slug:
        raise ValueError(f"Cannot generate slug from empty/invalid biz: {biz!r}")
    return slug


def biz_to_mp_wxs(biz: str) -> str:
    """Convert a Base64 WeChat __biz (or existing MP_WXS_<digits>) into a WeRead bookId."""
    cleaned = biz.strip()
    if not cleaned:
        raise ValueError("Cannot convert empty biz to MP_WXS ID")
    if cleaned.startswith("MP_WXS_"):
        suffix = cleaned[len("MP_WXS_") :]
        if suffix and suffix.isdigit():
            return cleaned
        raise ValueError(f"Invalid MP_WXS ID: {biz!r}")

    padded = cleaned + "=" * (-len(cleaned) % 4)
    try:
        decoded = base64.b64decode(padded, validate=True).decode("ascii")
    except Exception as exc:
        raise ValueError(f"Cannot Base64-decode biz {biz!r} into MP_WXS ID") from exc

    if not decoded or not decoded.isdigit():
        raise ValueError(f"Decoded biz {biz!r} -> {decoded!r} is not numeric")
    return f"MP_WXS_{decoded}"


def extract_article_url_from_html(html: str) -> str | None:
    """Extract and normalize a canonical mp.weixin.qq.com article URL from HTML."""
    for pat in _MSG_LINK_PATTERNS:
        m = pat.search(html)
        if not m:
            continue
        candidate = html_lib.unescape(m.group(1)).replace("\\/", "/").strip()
        if not candidate:
            continue
        try:
            normalized = normalize_wechat_url(candidate)
        except ValueError:
            continue
        if normalized.startswith("https://mp.weixin.qq.com/s"):
            return normalized
    return None


def extract_biz_from_url(url: str) -> str | None:
    """Extract __biz query parameter from a long WeChat URL if present."""
    parts = urlsplit(url.strip())
    qs = parse_qs(parts.query)
    vals = qs.get("__biz")
    return vals[0].strip() if vals and vals[0].strip() else None


def extract_meta_from_article_html(html: str) -> dict[str, Any]:
    """Extract biz, nickname, and publish_time (Unix int) from article HTML."""
    biz: str | None = None
    for pat in _BIZ_PATTERNS:
        m = pat.search(html)
        if m:
            candidate = m.group(1).strip()
            if candidate and candidate != "||":
                biz = candidate
                break

    nickname: str | None = None
    for pat in _NICKNAME_PATTERNS:
        m = pat.search(html)
        if m:
            candidate = html_lib.unescape(m.group(1)).strip()
            if candidate:
                nickname = candidate
                break

    publish_time: int | None = None
    for pat in _CT_PATTERNS:
        m = pat.search(html)
        if m:
            try:
                publish_time = int(m.group(1))
                break
            except ValueError:
                continue

    return {
        "biz": biz,
        "name": nickname,
        "publish_time": publish_time,
    }


def resolve_account_from_url(url: str, client: httpx.Client) -> dict[str, str]:
    """Resolve __biz and account nickname from any WeChat article URL.

    No WeChat login Cookie is required.
    """
    canonical = normalize_wechat_url(url)
    biz = extract_biz_from_url(canonical)
    name: str | None = None

    resp = client.get(
        canonical,
        headers={"User-Agent": MOBILE_WECHAT_UA},
        follow_redirects=True,
        timeout=20.0,
    )
    resp.raise_for_status()
    meta = extract_meta_from_article_html(resp.text)
    if not biz:
        biz = meta["biz"]
    name = meta["name"]

    if not biz:
        raise ValueError(f"Could not extract __biz from URL: {url}")

    return {
        "biz": biz,
        "slug": biz_to_slug(biz),
        "name": name or biz,
        "canonical_url": canonical,
    }
