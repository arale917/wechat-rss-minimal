from __future__ import annotations

import json
import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup, Comment, NavigableString, Tag

DROP_TAGS = ("script", "style", "noscript", "svg", "iframe")

BLOCK_TAGS = {
    "p",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "ul",
    "ol",
    "li",
    "blockquote",
    "pre",
    "table",
    "thead",
    "tbody",
    "tfoot",
    "tr",
    "hr",
    "figure",
    "figcaption",
    "dl",
    "dt",
    "dd",
}

GENERIC_CONTAINERS = {
    "section",
    "div",
    "article",
    "header",
    "footer",
    "main",
    "aside",
}

UNWRAP_INLINE_TAGS = {"span", "font"}

MSG_CDN_URL_RE = re.compile(r'var\s+msg_cdn_url\s*=\s*(["\'])(https?://[^"\']+)\1')

BLOCKED_MARKERS = (
    "环境异常",
    "完成验证后即可继续访问",
    "该内容已被发布者删除",
    "此内容因违规无法查看",
    "该公众号已被屏蔽",
    "操作频繁，请稍后再试",
)

FOOTER_NOISE_PATTERNS = (
    re.compile(r"长按(识别|扫描)二维码"),
    re.compile(r"点击上方蓝字关注"),
    re.compile(r"点(个|击|赞)(“|\"|「)?在看"),
    re.compile(r"关注(我们|公众号|本号)"),
    re.compile(r"往期(推荐|精选|回顾)"),
    re.compile(r"喜欢(本篇|的话|就)点(赞|在看|关注)"),
)

KEEP_ATTRS = {
    "a": ("href", "title"),
    "img": ("src", "alt", "referrerpolicy"),
    "td": ("colspan", "rowspan"),
    "th": ("colspan", "rowspan"),
}


class ArticleFetchError(Exception):
    """Raised when an article page is blocked, deleted, or yields empty content."""


def _is_footer_noise(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return True
    # Only drop short boilerplate lines to avoid removing real prose.
    if len(stripped) > 80:
        return False
    return any(p.search(stripped) for p in FOOTER_NOISE_PATTERNS)


def _has_meaningful_content(tag: Tag) -> bool:
    if tag.get_text(strip=True):
        return True
    return tag.find("img") is not None


def _upgrade_wechat_img_url(url: str) -> str:
    cleaned = url.strip()
    if cleaned.startswith(("http://mmbiz.qpic.cn/", "http://mmbiz.qlogo.cn/")):
        return "https://" + cleaned[len("http://") :]
    return cleaned


def _normalize_image_key(url: str) -> str:
    cleaned = _upgrade_wechat_img_url(url)
    parts = urlsplit(cleaned)
    host = parts.netloc.lower()
    if host.endswith("mmbiz.qpic.cn") or host.endswith("mmbiz.qlogo.cn"):
        segments = [s for s in parts.path.split("/") if s]
        if len(segments) >= 2 and segments[-1].isdigit():
            return segments[-2]
    return f"{host}{parts.path}"


def extract_cover_url_from_html(
    html: str,
    *,
    soup: BeautifulSoup | None = None,
) -> str | None:
    """Extract cover image URL from full WeChat HTML (<meta og:image> or msg_cdn_url)."""
    if not html or not html.strip():
        return None
    parsed = soup if soup is not None else BeautifulSoup(html, "html.parser")
    meta = parsed.find("meta", attrs={"property": "og:image"}) or parsed.find(
        "meta", attrs={"name": "og:image"}
    )
    if isinstance(meta, Tag):
        content = str(meta.get("content") or "").strip()
        if content.startswith(("http://", "https://")):
            return content
    match = MSG_CDN_URL_RE.search(html)
    if match:
        return match.group(2).strip()
    return None


def extract_cover_url_from_meta(raw_meta_json: str) -> str | None:
    """Safely extract cover image URL from stored raw_meta_json."""
    if not raw_meta_json or not raw_meta_json.strip():
        return None
    try:
        meta = json.loads(raw_meta_json)
    except (ValueError, TypeError):
        return None
    if not isinstance(meta, dict):
        return None
    cover = meta.get("cover")
    candidate = ""
    if isinstance(cover, dict):
        candidate = str(cover.get("pic") or "").strip()
    if not candidate:
        candidate = str(meta.get("pic") or "").strip()
    if candidate.startswith(("http://", "https://")):
        return candidate
    return None


def _wrap_inline_run(soup: BeautifulSoup, run: list[NavigableString | Tag]) -> None:
    has_meaningful = False
    for node in run:
        if isinstance(node, Comment):
            continue
        if isinstance(node, NavigableString):
            if str(node).strip():
                has_meaningful = True
                break
        elif isinstance(node, Tag) and (node.name == "img" or _has_meaningful_content(node)):
            has_meaningful = True
            break
    if not has_meaningful:
        return
    p_tag = soup.new_tag("p")
    run[0].insert_before(p_tag)
    for node in run:
        p_tag.append(node.extract())


def extract_and_clean_article(
    html: str,
    *,
    allow_fragment: bool = False,
    cover_url: str | None = None,
) -> tuple[str, str]:
    """Extract #js_content and return (raw_content_html, clean_html).

    When allow_fragment=True and no #js_content wrapper exists (and no blocked
    marker is present), treats the HTML payload itself as the article fragment.
    Raises ArticleFetchError if the page is a verification/deleted page or empty.
    """
    if not html or not html.strip():
        raise ArticleFetchError("Empty article HTML response")

    soup = BeautifulSoup(html, "html.parser")
    content_div = soup.find("div", id="js_content") or soup.find(
        "div", class_="rich_media_content"
    )
    resolved_cover = (
        cover_url if cover_url is not None else extract_cover_url_from_html(html, soup=soup)
    )

    if content_div is None:
        page_text = soup.get_text(" ", strip=True)
        for marker in BLOCKED_MARKERS:
            if marker in page_text:
                raise ArticleFetchError(f"WeChat blocked/unavailable page: {marker}")
        if not allow_fragment:
            raise ArticleFetchError("Missing #js_content container")
        raw_content_html = html.strip()
        clean_html = clean_content_fragment(raw_content_html, cover_url=resolved_cover)
        return raw_content_html, clean_html

    raw_content_html = str(content_div)
    clean_html = clean_content_fragment(raw_content_html, cover_url=resolved_cover)
    return raw_content_html, clean_html


def clean_content_fragment(
    raw_content_html: str,
    *,
    cover_url: str | None = None,
) -> str:
    """Clean a stored #js_content HTML fragment (safe for 0-API offline reclean)."""
    soup = BeautifulSoup(raw_content_html, "html.parser")
    root = soup.find("div", id="js_content") or soup.find(
        "div", class_="rich_media_content"
    )
    if root is None:
        root = soup

    for tag_name in DROP_TAGS:
        for el in root.find_all(tag_name):
            el.decompose()

    # Restore lazy-loaded WeChat images and strip styling/tracking attributes.
    for img in root.find_all("img"):
        data_src = img.get("data-src") or img.get("data-original")
        if data_src:
            img["src"] = _upgrade_wechat_img_url(str(data_src))
        elif img.get("src"):
            img["src"] = _upgrade_wechat_img_url(str(img["src"]))
        if not img.get("src"):
            img.decompose()
            continue
        img["referrerpolicy"] = "no-referrer"

    for tag in list(root.find_all(True)):
        allowed = KEEP_ATTRS.get(tag.name, ())
        for attr in list(tag.attrs.keys()):
            if attr not in allowed:
                del tag.attrs[attr]

    # Unwrap styling-only inline wrappers (<span leaf="">, <font>, etc.).
    for tag in list(root.find_all(UNWRAP_INLINE_TAGS)):
        if tag.parent is not None:
            tag.unwrap()

    # Normalize generic layout containers (<section>, <div>, ...) bottom-up into <p>
    # so strict RSS readers like Miniflux preserve every paragraph break.
    heading_or_p = ["p", "h1", "h2", "h3", "h4", "h5", "h6"]
    for tag in reversed(list(root.find_all(GENERIC_CONTAINERS))):
        if tag.parent is None:
            continue
        if not _has_meaningful_content(tag):
            tag.decompose()
            continue
        if tag.find(BLOCK_TAGS) is None:
            if tag.find_parent(heading_or_p) is not None:
                tag.unwrap()
            else:
                tag.name = "p"
        else:
            if tag.find_parent(heading_or_p) is None:
                run: list[NavigableString | Tag] = []
                for child in list(tag.children):
                    if isinstance(child, Tag) and child.name in BLOCK_TAGS:
                        if run:
                            _wrap_inline_run(soup, run)
                            run = []
                    else:
                        run.append(child)
                if run:
                    _wrap_inline_run(soup, run)
            tag.unwrap()

    # Remove empty <p> blocks that contain neither text nor images.
    for tag in list(root.find_all("p")):
        if tag.parent is not None and not _has_meaningful_content(tag):
            tag.decompose()

    # Conservatively trim trailing boilerplate paragraphs (QR / follow / like prompts).
    direct_children = [c for c in root.children if isinstance(c, Tag)]
    for child in reversed(direct_children):
        if child.name == "img" or child.find("img") is not None:
            break
        text = child.get_text(" ", strip=True)
        if _is_footer_noise(text):
            child.decompose()
            continue
        break

    plain_text = root.get_text(" ", strip=True)
    if not plain_text and root.find("img") is None:
        raise ArticleFetchError("Cleaned article content is empty")

    # Prepend cover image if provided and not already present in the article body.
    if cover_url and cover_url.strip().startswith(("http://", "https://")):
        clean_cover_url = _upgrade_wechat_img_url(cover_url)
        cover_key = _normalize_image_key(clean_cover_url)
        existing_keys = {
            _normalize_image_key(str(img.get("src") or ""))
            for img in root.find_all("img")
            if img.get("src")
        }
        if cover_key not in existing_keys:
            cover_p = soup.new_tag("p")
            cover_img = soup.new_tag(
                "img",
                attrs={
                    "alt": "封面图",
                    "referrerpolicy": "no-referrer",
                    "src": clean_cover_url,
                },
            )
            cover_p.append(cover_img)
            root.insert(0, cover_p)

    # Output inner HTML of root container.
    if isinstance(root, Tag) and root.name == "div":
        return root.decode_contents().strip()
    return str(root).strip()
