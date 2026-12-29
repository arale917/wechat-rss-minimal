import httpx
import pytest
import respx

from wechat_rss_minimal.weread_client import (
    WEREAD_CONTENT_URL,
    WEREAD_COVER_URL,
    WEREAD_RENEWAL_URL,
    AuthExpiredError,
    RateLimitError,
    WeReadClient,
    merge_set_cookies,
)


def test_merge_set_cookies_updates_and_ignores_expired():
    resp = httpx.Response(
        200,
        headers=[
            ("Set-Cookie", "wr_skey=new_skey_456; Path=/; HttpOnly"),
            ("Set-Cookie", "wr_rt=EXPIRED; Path=/"),
            ("Set-Cookie", "wr_tmp=; Path=/"),
            ("Set-Cookie", "wr_new=val1; Path=/"),
        ],
    )
    merged, updated = merge_set_cookies("wr_vid=123; wr_skey=old_skey; wr_rt=keep_rt", [resp])
    assert updated == ["wr_skey", "wr_new"]
    assert "wr_vid=123" in merged
    assert "wr_skey=new_skey_456" in merged
    assert "wr_rt=keep_rt" in merged
    assert "wr_new=val1" in merged
    assert "wr_tmp=" not in merged


@respx.mock
def test_fetch_mp_cover_propagates_set_cookie_updates():
    saved_cookies: list[str] = []
    respx.get(WEREAD_COVER_URL).mock(
        return_value=httpx.Response(
            200,
            headers=[("Set-Cookie", "wr_skey=renewed_key; Path=/; HttpOnly")],
            json={"reviewId": "abc~def", "title": "测试标题"},
        )
    )
    with WeReadClient() as client:
        data = client.fetch_mp_cover(
            cookie="wr_vid=111; wr_skey=old_key",
            book_id="MP_WXS_3084135320",
            on_cookie_updated=saved_cookies.append,
        )
    assert data["reviewId"] == "abc~def"
    assert len(saved_cookies) == 1
    assert "wr_skey=renewed_key" in saved_cookies[0]


@respx.mock
def test_auth_401_triggers_single_renewal_and_retries_successfully():
    cover_route = respx.get(WEREAD_COVER_URL).mock(
        side_effect=[
            httpx.Response(401, json={"errCode": -2012, "errMsg": "登录超时"}),
            httpx.Response(200, json={"reviewId": "rev123", "title": "续期后成功"}),
        ]
    )
    shelf_route = respx.get(WEREAD_RENEWAL_URL).mock(
        return_value=httpx.Response(
            200,
            headers=[("Set-Cookie", "wr_skey=fresh_key; Path=/; HttpOnly")],
            text="<html>shelf</html>",
        )
    )
    saved_cookies: list[str] = []
    with WeReadClient() as client:
        data = client.fetch_mp_cover(
            cookie="wr_vid=111; wr_skey=stale_key; wr_rt=good_rt",
            book_id="MP_WXS_3084135320",
            on_cookie_updated=saved_cookies.append,
        )
    assert data["title"] == "续期后成功"
    assert cover_route.call_count == 2
    assert shelf_route.call_count == 1
    assert "wr_skey=fresh_key" in saved_cookies[-1]


@respx.mock
def test_auth_2012_without_fresh_cookie_raises_expired():
    respx.get(WEREAD_COVER_URL).mock(
        return_value=httpx.Response(200, json={"errCode": -2012, "errMsg": "登录超时"})
    )
    respx.get(WEREAD_RENEWAL_URL).mock(return_value=httpx.Response(200, text="<html>login</html>"))
    with WeReadClient() as client:
        with pytest.raises(AuthExpiredError):
            client.fetch_mp_cover(
                cookie="wr_vid=111; wr_skey=dead_key",
                book_id="MP_WXS_3084135320",
            )


@respx.mock
def test_rate_limit_429_and_2041_raise_immediately_without_renewal():
    shelf_route = respx.get(WEREAD_RENEWAL_URL).mock(return_value=httpx.Response(200))

    respx.get(WEREAD_COVER_URL).mock(return_value=httpx.Response(429))
    with WeReadClient() as client:
        with pytest.raises(RateLimitError):
            client.fetch_mp_cover(cookie="wr_vid=1; wr_skey=2", book_id="MP_WXS_1")

    respx.get(WEREAD_COVER_URL).mock(
        return_value=httpx.Response(200, json={"errCode": -2041, "errMsg": "rate limited"})
    )
    with WeReadClient() as client:
        with pytest.raises(RateLimitError):
            client.fetch_mp_cover(cookie="wr_vid=1; wr_skey=2", book_id="MP_WXS_1")

    assert shelf_route.call_count == 0


@respx.mock
def test_fetch_mp_content_handles_html_and_json():
    respx.get(WEREAD_CONTENT_URL).mock(
        return_value=httpx.Response(
            200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            text=(
                '<html><script>var ct = "1735056000"; '
                'var msg_link = "https://mp.weixin.qq.com/s/shortABC";</script>'
                '<body><div id="js_content"><p>HTML正文</p></div></body></html>'
            ),
        )
    )
    with WeReadClient() as client:
        res_html = client.fetch_mp_content(cookie="wr_vid=1; wr_skey=2", review_id="shortABC")
    assert res_html["content_type"] == "html"
    assert res_html["publish_time"] == 1735056000
    assert res_html["url"] == "https://mp.weixin.qq.com/s/shortABC"

    respx.get(WEREAD_CONTENT_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "errCode": 0,
                "content": "<p>JSON正文内容</p>",
                "createTime": 1735059999,
                "url": "https://mp.weixin.qq.com/s/jsonXYZ?chksm=noise",
            },
        )
    )
    with WeReadClient() as client:
        res_json = client.fetch_mp_content(cookie="wr_vid=1; wr_skey=2", review_id="jsonXYZ")
    assert res_json["content_type"] == "json"
    assert res_json["publish_time"] == 1735059999
    assert "JSON正文内容" in res_json["html"]


def test_resolve_canonical_url_maps_tilde_to_underscore():
    url = WeReadClient.resolve_canonical_url(
        cover={},
        content={"url": None, "html": ""},
        review_id="yvLKiOm~5JBieS0oLN~BMQ",
    )
    assert url == "https://mp.weixin.qq.com/s/yvLKiOm_5JBieS0oLN_BMQ"


@respx.mock
def test_probe_account_redacts_all_cookie_values():
    secret_cookie_val = "ULTRA_SECRET_SKEY_99999"
    respx.get(WEREAD_COVER_URL).mock(
        return_value=httpx.Response(
            200,
            json={"reviewId": "yvLKiOm~5JBieS0oLN~BMQ", "title": "探测文章"},
        )
    )
    respx.get(WEREAD_CONTENT_URL).mock(
        return_value=httpx.Response(
            200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            text=(
                '<script>var ct = "1735056000";</script>'
                '<div id="js_content"><p>这是探测正文。</p></div>'
            ),
        )
    )
    with WeReadClient() as client:
        report = client.probe_account(
            cookie=f"wr_vid=12345; wr_skey={secret_cookie_val}",
            biz="MzA4NDEzNTMyMA==",
            delay_seconds=0.0,
        )
    assert report["book_id"] == "MP_WXS_3084135320"
    assert report["clean_ok"] is True
    assert report["has_js_content"] is True
    assert report["extracted_publish_time"] == 1735056000
    assert report["resolved_canonical_url"] == "https://mp.weixin.qq.com/s/yvLKiOm_5JBieS0oLN_BMQ"
    assert secret_cookie_val not in str(report)


@respx.mock
def test_transport_error_retries_and_recovers():
    import pytest

    route = respx.get(WEREAD_COVER_URL).mock(
        side_effect=[
            httpx.ConnectError("[Errno -3] Temporary failure in name resolution"),
            httpx.ConnectError("[Errno -3] Temporary failure in name resolution"),
            httpx.Response(200, json={"reviewId": "r_recovered_1", "title": "恢复成功"}),
        ]
    )
    with WeReadClient(max_transport_retries=2, retry_backoff_base=0.0) as client:
        data = client.fetch_mp_cover(cookie="wr_vid=1; wr_skey=2", book_id="MP_WXS_3084135320")
    assert data["reviewId"] == "r_recovered_1"
    assert route.call_count == 3

    # Exhausting retries raises the underlying TransportError
    calls_before = route.call_count
    route_fail = respx.get(WEREAD_COVER_URL).mock(
        side_effect=[
            httpx.ConnectError("[Errno -3] Temporary failure in name resolution"),
            httpx.ConnectError("[Errno -3] Temporary failure in name resolution"),
            httpx.ConnectError("[Errno -3] Temporary failure in name resolution"),
        ]
    )
    with WeReadClient(max_transport_retries=2, retry_backoff_base=0.0) as client:
        with pytest.raises(httpx.ConnectError):
            client.fetch_mp_cover(cookie="wr_vid=1; wr_skey=2", book_id="MP_WXS_3084135320")
    assert route_fail.call_count - calls_before == 3
