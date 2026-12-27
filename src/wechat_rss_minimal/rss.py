from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import datetime
from email.utils import format_datetime
from typing import Any
from xml.sax.saxutils import escape, quoteattr

from wechat_rss_minimal.config import TZ_SHANGHAI


def _cdata(text: str) -> str:
    safe = text.replace("]]>", "]]]]><![CDATA[>")
    return f"<![CDATA[{safe}]]>"


def format_rfc822_shanghai(unix_ts: int) -> str:
    dt = datetime.fromtimestamp(unix_ts, tz=TZ_SHANGHAI)
    return format_datetime(dt)


def format_channel_title(name: str, prefix: str) -> str:
    if prefix and not name.startswith(prefix):
        return f"{prefix}{name}"
    return name


def make_stable_guid(biz: str, canonical_url: str, aid: str | None = None) -> str:
    if aid and aid.strip():
        return f"wechat:{biz}:{aid.strip()}"
    digest = hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()[:16]
    return f"wechat:{biz}:{digest}"


def compute_feed_etag(account: dict[str, Any], articles: list[dict[str, Any]]) -> tuple[str, int]:
    """Return (etag, last_modified_unix_ts) for HTTP caching / 304."""
    if not articles:
        ts = int(account.get("last_synced_at") or account.get("created_at") or 0)
        seed = f"{account['slug']}:empty:{ts}"
    else:
        ts = max(int(a.get("fetched_at") or a["published_at"]) for a in articles)
        latest_guid = articles[0]["guid"]
        seed = f"{account['slug']}:{len(articles)}:{latest_guid}:{ts}"
    etag = f'"{hashlib.sha256(seed.encode("utf-8")).hexdigest()[:24]}"'
    return etag, ts


def render_rss(
    account: dict[str, Any],
    articles: list[dict[str, Any]],
    *,
    base_url: str,
    title_prefix: str = "公众号-",
) -> str:
    """Render a deterministic RSS 2.0 XML feed without any template engine."""
    channel_title = format_channel_title(account["name"], title_prefix)
    feed_url = f"{base_url.rstrip('/')}/feed/{account['slug']}.xml"
    last_build_ts = (
        max(int(a["published_at"]) for a in articles)
        if articles
        else int(account.get("last_synced_at") or account.get("created_at") or 0)
    )

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "  <channel>",
        f"    <title>{escape(channel_title)}</title>",
        f"    <link>{escape(feed_url)}</link>",
        f'    <atom:link href={quoteattr(feed_url)} rel="self" type="application/rss+xml"/>',
        f"    <description>{escape(channel_title)} - WeChat RSS</description>",
        "    <language>zh-CN</language>",
    ]
    if last_build_ts > 0:
        lines.append(f"    <lastBuildDate>{format_rfc822_shanghai(last_build_ts)}</lastBuildDate>")

    for art in articles:
        if art.get("fetch_status") != "ok":
            continue
        author = art.get("author") or account["name"]
        lines.extend(
            [
                "    <item>",
                f"      <title>{escape(art['title'])}</title>",
                f"      <link>{escape(art['canonical_url'])}</link>",
                f'      <guid isPermaLink="false">{escape(art["guid"])}</guid>',
                f"      <pubDate>{format_rfc822_shanghai(int(art['published_at']))}</pubDate>",
                f"      <author>{escape(author)}</author>",
                f"      <description>{_cdata(art['clean_html'])}</description>",
                "    </item>",
            ]
        )

    lines.extend(["  </channel>", "</rss>", ""])
    return "\n".join(lines)


def render_opml(
    accounts: list[dict[str, Any]],
    *,
    base_url: str,
    title_prefix: str = "公众号-",
) -> str:
    """Render standard OPML 2.0 XML grouped by category."""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for acc in accounts:
        if not acc.get("enabled", 1):
            continue
        grouped[acc.get("category") or "WeChat"].append(acc)

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<opml version="2.0">',
        "  <head>",
        "    <title>WeChat RSS Minimal Subscriptions</title>",
        "  </head>",
        "  <body>",
    ]

    for category in sorted(grouped.keys()):
        lines.append(
            f"    <outline text={quoteattr(category)} title={quoteattr(category)}>"
        )
        for acc in grouped[category]:
            title = format_channel_title(acc["name"], title_prefix)
            xml_url = f"{base_url.rstrip('/')}/feed/{acc['slug']}.xml"
            lines.append(
                f'      <outline type="rss" text={quoteattr(title)} '
                f"title={quoteattr(title)} xmlUrl={quoteattr(xml_url)}/>"
            )
        lines.append("    </outline>")

    lines.extend(["  </body>", "</opml>", ""])
    return "\n".join(lines)
