import pytest

from wechat_rss_minimal.cleaner import ArticleFetchError, extract_and_clean_article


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
