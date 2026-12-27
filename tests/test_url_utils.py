import httpx
import pytest
import respx

from wechat_rss_minimal.url_utils import (
    biz_to_mp_wxs,
    biz_to_slug,
    extract_article_url_from_html,
    extract_biz_from_url,
    extract_meta_from_article_html,
    normalize_wechat_url,
    resolve_account_from_url,
)


def test_normalize_short_url_strips_tracking_params():
    raw = "http://mp.weixin.qq.com/s/AbCdEf12345?chksm=xyz&scene=21#wechat_redirect"
    assert normalize_wechat_url(raw) == "https://mp.weixin.qq.com/s/AbCdEf12345"


def test_normalize_long_url_keeps_only_canonical_params_in_order():
    raw = (
        "https://mp.weixin.qq.com/s?sn=abc123&chksm=999&__biz=MzA123==&scene=126"
        "&idx=1&mid=265001&poc_token=secret&clicktime=1700000000#rd"
    )
    assert (
        normalize_wechat_url(raw)
        == "https://mp.weixin.qq.com/s?__biz=MzA123%3D%3D&mid=265001&idx=1&sn=abc123"
    )


def test_biz_to_slug_is_url_safe():
    assert biz_to_slug("MzA123+abc/def==") == "MzA123-abc_def"


def test_extract_biz_from_url():
    url = "https://mp.weixin.qq.com/s?__biz=MzA999==&mid=1&idx=1&sn=x"
    assert extract_biz_from_url(url) == "MzA999=="
    assert extract_biz_from_url("https://mp.weixin.qq.com/s/shortid") is None


def test_extract_meta_from_article_html():
    html = """
    <html><body>
      <script>
        var biz = "MzA111222==";
        var nickname = htmlDecode("猫笔刀 &amp; 朋友");
        var ct = "1735000000";
      </script>
    </body></html>
    """
    meta = extract_meta_from_article_html(html)
    assert meta["biz"] == "MzA111222=="
    assert meta["name"] == "猫笔刀 & 朋友"
    assert meta["publish_time"] == 1735000000


@respx.mock
def test_resolve_account_from_short_url():
    short_url = "https://mp.weixin.qq.com/s/short123"
    respx.get(short_url).mock(
        return_value=httpx.Response(
            200,
            text='<script>var biz = "MzAxMjM=="; var nickname = "测试号";</script>',
        )
    )
    with httpx.Client(trust_env=False) as client:
        info = resolve_account_from_url(short_url, client)
    assert info == {
        "biz": "MzAxMjM==",
        "slug": "MzAxMjM",
        "name": "测试号",
        "canonical_url": short_url,
    }


def test_normalize_rejects_empty_or_bad_scheme():
    with pytest.raises(ValueError):
        normalize_wechat_url("   ")
    with pytest.raises(ValueError):
        normalize_wechat_url("javascript:alert(1)")


def test_biz_to_mp_wxs_conversions():
    assert biz_to_mp_wxs("MzA4NDEzNTMyMA==") == "MP_WXS_3084135320"
    assert biz_to_mp_wxs("MzA4NDEzNTMyMA") == "MP_WXS_3084135320"
    assert biz_to_mp_wxs("MP_WXS_3084135320") == "MP_WXS_3084135320"
    with pytest.raises(ValueError):
        biz_to_mp_wxs("   ")
    with pytest.raises(ValueError):
        biz_to_mp_wxs("MP_WXS_abc")
    with pytest.raises(ValueError):
        biz_to_mp_wxs("aGVsbG8=")  # decodes to "hello", non-numeric


def test_extract_article_url_from_html():
    html_msg_link = (
        '<script>var msg_link = '
        '"http://mp.weixin.qq.com/s?__biz=MzA1==&amp;mid=1&amp;idx=1&amp;sn=abc&amp;chksm=x";'
        '</script>'
    )
    assert (
        extract_article_url_from_html(html_msg_link)
        == "https://mp.weixin.qq.com/s?__biz=MzA1%3D%3D&mid=1&idx=1&sn=abc"
    )
    html_og = '<meta property="og:url" content="https://mp.weixin.qq.com/s/short_id_123?scene=21">'
    assert extract_article_url_from_html(html_og) == "https://mp.weixin.qq.com/s/short_id_123"
    assert extract_article_url_from_html("<html><body>no link here</body></html>") is None
