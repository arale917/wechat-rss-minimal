import json

import pytest

from wechat_rss_minimal.cleaner import (
    ArticleFetchError,
    extract_and_clean_article,
    extract_cover_url_from_meta,
)


def test_extract_and_clean_preserves_structure_and_restores_images():
    html = """
    <html><body>
      <div id="js_content" style="visibility: hidden;">
        <script>alert('xss')</script>
        <style>.x { color: red; }</style>
        <p class="foo" style="font-size:16px">第一段正文。</p>
        <h2>小标题</h2>
        <p><img data-src="https://mmbiz.qpic.cn/img1.jpg" class="lazy" alt="图1"></p>
        <ul><li>要点一</li><li>要点二</li></ul>
        <p>   </p>
        <p>长按识别二维码关注我们</p>
      </div>
    </body></html>
    """
    raw, clean = extract_and_clean_article(html)
    assert "js_content" in raw
    assert "第一段正文。" in clean
    assert "<h2>小标题</h2>" in clean
    assert 'src="https://mmbiz.qpic.cn/img1.jpg"' in clean
    assert 'referrerpolicy="no-referrer"' in clean
    assert "<li>要点一</li>" in clean
    assert "<script" not in clean
    assert "<style" not in clean
    assert "长按识别二维码" not in clean
    assert "font-size" not in clean


def test_section_and_div_paragraphs_converted_to_p_without_wrapping_artifacts():
    html = """
    <html><body>
      <div id="js_content">
        <section><span leaf="">第一段内容。</span></section>
        <section><font><span>第二段内容。</span></font></section>
        <div>第三段内容。</div>
        <section><img data-src="http://mmbiz.qpic.cn/mmbiz_jpg/abc123/640?wx_fmt=jpeg"/></section>
        <section>
          <section>
            前导文字
            <p>嵌套段落一。</p>
            <p><section><span>嵌套段落二。</span></section></p>
          </section>
        </section>
      </div>
    </body></html>
    """
    _, clean = extract_and_clean_article(html)
    assert "<p>第一段内容。</p>" in clean
    assert "<p>第二段内容。</p>" in clean
    assert "<p>第三段内容。</p>" in clean
    assert "<p>前导文字</p>" in clean or "<p>\n            前导文字" in clean
    assert "<p>嵌套段落一。</p>" in clean
    assert "<p>嵌套段落二。</p>" in clean
    assert "<section" not in clean
    assert "<div" not in clean
    assert "<span" not in clean
    assert "<font" not in clean
    assert "<p><p>" not in clean
    assert 'src="https://mmbiz.qpic.cn/mmbiz_jpg/abc123/640?wx_fmt=jpeg"' in clean


def test_cover_image_prepended_and_deduplicated():
    body = """
    <html>
      <head>
        <meta property="og:image"
              content="http://mmbiz.qpic.cn/mmbiz_jpg/COVER_ID_1/0?wx_fmt=jpeg" />
      </head>
      <body>
        <div id="js_content">
          <section>正文段落。</section>
        </div>
      </body>
    </html>
    """
    _, clean_og = extract_and_clean_article(body)
    assert clean_og.startswith(
        '<p><img alt="封面图" referrerpolicy="no-referrer" '
        'src="https://mmbiz.qpic.cn/mmbiz_jpg/COVER_ID_1/0?wx_fmt=jpeg"/></p>'
    )
    assert "<p>正文段落。</p>" in clean_og

    # Explicit cover_url overrides og:image and upgrades http://mmbiz.qlogo.cn/.
    _, clean_explicit = extract_and_clean_article(
        body, cover_url="http://mmbiz.qlogo.cn/mmbiz_jpg/EXPLICIT_ID/0?wx_fmt=jpeg"
    )
    assert 'src="https://mmbiz.qlogo.cn/mmbiz_jpg/EXPLICIT_ID/0?wx_fmt=jpeg"' in clean_explicit
    assert "COVER_ID_1" not in clean_explicit

    # Deduplicate when body already contains the same mmbiz image ID with different size suffix.
    body_with_same_img = """
    <html><body>
      <div id="js_content">
        <section><img data-src="https://mmbiz.qpic.cn/mmbiz_jpg/SAME_ID/640?wx_fmt=jpeg&amp;from=appmsg"/></section>
        <section>正文。</section>
      </div>
    </body></html>
    """
    _, clean_dedup = extract_and_clean_article(
        body_with_same_img,
        cover_url="https://mmbiz.qpic.cn/mmbiz_jpg/SAME_ID/0?wx_fmt=jpeg",
    )
    assert clean_dedup.count("<img") == 1
    assert 'alt="封面图"' not in clean_dedup

    # extract_cover_url_from_meta handles nested and flat structures safely.
    assert (
        extract_cover_url_from_meta(
            json.dumps({"cover": {"pic": "https://mmbiz.qpic.cn/mmbiz_jpg/X/0?wx_fmt=jpeg"}})
        )
        == "https://mmbiz.qpic.cn/mmbiz_jpg/X/0?wx_fmt=jpeg"
    )
    assert (
        extract_cover_url_from_meta(json.dumps({"pic": "http://mmbiz.qpic.cn/mmbiz_jpg/Y/0"}))
        == "http://mmbiz.qpic.cn/mmbiz_jpg/Y/0"
    )
    assert extract_cover_url_from_meta("not-json") is None


def test_extract_raises_on_verification_page():
    html = "<html><body><div>环境异常，完成验证后即可继续访问</div></body></html>"
    with pytest.raises(ArticleFetchError, match="环境异常"):
        extract_and_clean_article(html)


def test_extract_raises_on_empty_content():
    html = '<html><body><div id="js_content"><p>   </p><script>x()</script></div></body></html>'
    with pytest.raises(ArticleFetchError, match="empty"):
        extract_and_clean_article(html)


def test_extract_allow_fragment_cleans_and_still_blocks_markers():
    fragment = '<p>来自微信读书 JSON 的正文段落。</p><img data-src="https://mmbiz.qpic.cn/a.jpg">'
    raw, clean = extract_and_clean_article(fragment, allow_fragment=True)
    assert "来自微信读书 JSON 的正文段落。" in raw
    assert "来自微信读书 JSON 的正文段落。" in clean
    assert 'referrerpolicy="no-referrer"' in clean

    blocked = "<div>环境异常，完成验证后即可继续访问</div>"
    with pytest.raises(ArticleFetchError, match="环境异常"):
        extract_and_clean_article(blocked, allow_fragment=True)
