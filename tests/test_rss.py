import xml.etree.ElementTree as ET

from wechat_rss_minimal.rss import (
    compute_feed_etag,
    make_stable_guid,
    render_opml,
    render_rss,
)


def _sample_account() -> dict:
    return {
        "biz": "MzA123==",
        "slug": "MzA123",
        "name": "猫笔刀",
        "category": "essay",
        "enabled": 1,
        "last_synced_at": 1735100000,
        "created_at": 1735000000,
    }


def _sample_articles() -> list[dict]:
    return [
        {
            "guid": make_stable_guid("MzA123==", "https://mp.weixin.qq.com/s/abc", "2247483647_1"),
            "canonical_url": "https://mp.weixin.qq.com/s/abc",
            "title": "测试 <标题> & 内容",
            "author": "猫笔刀",
            "published_at": 1735056000,  # 2024-12-25 00:00:00 +0800
            "clean_html": "<p>正文里包含 ]]> 和 <strong>加粗</strong>。</p>",
            "fetch_status": "ok",
            "fetched_at": 1735056100,
        },
        {
            "guid": "wechat:MzA123==:failed",
            "canonical_url": "https://mp.weixin.qq.com/s/fail",
            "title": "不应输出的失败文章",
            "author": "猫笔刀",
            "published_at": 1735055000,
            "clean_html": "",
            "fetch_status": "failed",
            "fetched_at": 1735055100,
        },
    ]


def test_render_rss_valid_xml_full_text_and_timezone():
    account = _sample_account()
    articles = _sample_articles()
    xml_text = render_rss(
        account, articles, base_url="http://127.0.0.1:8090", title_prefix="公众号-"
    )

    root = ET.fromstring(xml_text)
    channel = root.find("channel")
    assert channel is not None
    assert channel.findtext("title") == "公众号-猫笔刀"

    items = channel.findall("item")
    assert len(items) == 1  # failed article excluded
    item = items[0]
    assert item.findtext("title") == "测试 <标题> & 内容"
    assert item.findtext("link") == "https://mp.weixin.qq.com/s/abc"
    assert item.findtext("guid") == "wechat:MzA123==:2247483647_1"
    pub_date = item.findtext("pubDate")
    assert pub_date is not None and pub_date.endswith("+0800")
    desc = item.findtext("description")
    assert desc is not None and "]]>" in desc and "<strong>加粗</strong>" in desc


def test_render_opml_grouped_by_category():
    accounts = [
        _sample_account(),
        {
            "biz": "MzB456==",
            "slug": "MzB456",
            "name": "快讯号",
            "category": "news_flash",
            "enabled": 1,
        },
    ]
    opml = render_opml(accounts, base_url="http://wechat-rss-minimal:8090", title_prefix="公众号-")
    root = ET.fromstring(opml)
    outlines = root.findall("./body/outline")
    categories = [o.attrib["title"] for o in outlines]
    assert categories == ["essay", "news_flash"]
    essay_feed = outlines[0].find("outline")
    assert essay_feed is not None
    assert essay_feed.attrib["xmlUrl"] == "http://wechat-rss-minimal:8090/feed/MzA123.xml"


def test_etag_is_deterministic_and_changes_on_new_article():
    account = _sample_account()
    articles = _sample_articles()[:1]
    etag1, ts1 = compute_feed_etag(account, articles)
    etag2, ts2 = compute_feed_etag(account, articles)
    assert etag1 == etag2 and ts1 == ts2

    more = [
        {
            **articles[0],
            "guid": "wechat:MzA123==:new",
            "fetched_at": ts1 + 10,
        },
        articles[0],
    ]
    etag3, _ = compute_feed_etag(account, more)
    assert etag3 != etag1
