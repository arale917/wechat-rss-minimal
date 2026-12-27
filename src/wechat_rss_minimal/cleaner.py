from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag

DROP_TAGS = ("script", "style", "noscript", "svg", "iframe")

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


def extract_and_clean_article(
    html: str,
    *,
    allow_fragment: bool = False,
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

    if content_div is None:
        page_text = soup.get_text(" ", strip=True)
        for marker in BLOCKED_MARKERS:
            if marker in page_text:
                raise ArticleFetchError(f"WeChat blocked/unavailable page: {marker}")
        if not allow_fragment:
            raise ArticleFetchError("Missing #js_content container")
        raw_content_html = html.strip()
        clean_html = clean_content_fragment(raw_content_html)
        return raw_content_html, clean_html

    raw_content_html = str(content_div)
    clean_html = clean_content_fragment(raw_content_html)
    return raw_content_html, clean_html


def clean_content_fragment(raw_content_html: str) -> str:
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
            img["src"] = str(data_src).strip()
        if not img.get("src"):
            img.decompose()
            continue
        img["referrerpolicy"] = "no-referrer"

    for tag in list(root.find_all(True)):
        allowed = KEEP_ATTRS.get(tag.name, ())
        for attr in list(tag.attrs.keys()):
            if attr not in allowed:
                del tag.attrs[attr]

    # Remove empty <p> / <section> blocks that contain neither text nor images.
    for tag in list(root.find_all(["p", "section"])):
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

    # Output inner HTML of root container.
    if isinstance(root, Tag) and root.name == "div":
        return root.decode_contents().strip()
    return str(root).strip()
