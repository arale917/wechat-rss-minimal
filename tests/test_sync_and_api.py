from pathlib import Path

import httpx
import respx
from fastapi.testclient import TestClient

from wechat_rss_minimal.app import create_app
from wechat_rss_minimal.cleaner import clean_content_fragment, extract_cover_url_from_meta
from wechat_rss_minimal.config import Settings
from wechat_rss_minimal.db import Database
from wechat_rss_minimal.sync import sync_all
from wechat_rss_minimal.weread_client import (
    WEREAD_CONTENT_URL,
    WEREAD_COVER_URL,
    WEREAD_RENEWAL_URL,
    WeReadClient,
)


def _make_settings(
    tmp_path: Path,
    admin_token: str = "",
    allow_anonymous_admin: bool = False,
) -> Settings:
    return Settings(
        db_path=str(tmp_path / "test.db"),
        enable_scheduler=False,
        request_delay_min=0.0,
        request_delay_max=0.0,
        article_delay_min=0.0,
        article_delay_max=0.0,
        admin_token=admin_token,
        allow_anonymous_admin=allow_anonymous_admin,
        feed_base_url="http://testserver",
    )


@respx.mock
def test_sync_weread_cover_content_skip_and_circuit_break(tmp_path: Path):
    settings = _make_settings(tmp_path)
    db = Database(settings.db_path)
    # 3084135320 -> MzA4NDEzNTMyMA==
    db.upsert_account("MzA4NDEzNTMyMA==", "MzA4NDEzNTMyMA", "测试号A", "essay")
    # 3095446573 -> MzA5NTQ0NjU3Mw==
    db.upsert_account("MzA5NTQ0NjU3Mw==", "MzA5NTQ0NjU3Mw", "测试号B", "essay")
    db.set_auth("Cookie: wr_vid=1001; wr_skey=old_skey; wr_rt=good_rt\n")

    cover_route = respx.get(WEREAD_COVER_URL).mock(
        return_value=httpx.Response(
            200,
            headers=[("Set-Cookie", "wr_skey=refreshed_skey_1; Path=/; HttpOnly")],
            json={
                "reviewId": "yvLKiOm~5JBieS0oLN~BMQ",
                "title": "第一篇文章",
                "pic": "https://mmbiz.qpic.cn/mmbiz_jpg/COVER1/0?wx_fmt=jpeg",
                "url": "https://mp.weixin.qq.com/s/yvLKiOm_5JBieS0oLN_BMQ?chksm=noise",
            },
        )
    )
    content_route = respx.get(WEREAD_CONTENT_URL).mock(
        return_value=httpx.Response(
            200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            text=(
                '<html><script>var ct = "1735056000";</script>'
                '<body><div id="js_content"><p>完整正文内容。</p></div></body></html>'
            ),
        )
    )

    with WeReadClient() as client:
        summary = sync_all(db, client, settings, only_slug="MzA4NDEzNTMyMA")
    assert summary["status"] == "ok"
    assert summary["accounts"][0]["fetched"] == 1
    assert "MP_WXS_3084135320" in str(cover_route.calls[0].request.url)
    assert content_route.call_count == 1
    assert "wr_skey=refreshed_skey_1" in db.get_auth()["cookie"]

    # Second sync with same reviewId must skip /web/mp/content completely.
    with WeReadClient() as client:
        summary_skip = sync_all(db, client, settings, only_slug="MzA4NDEzNTMyMA")
    assert summary_skip["status"] == "ok"
    assert summary_skip["accounts"][0]["skipped"] == 1
    assert content_route.call_count == 1

    # Now simulate auth expiration without cookie renewal — cached article must remain intact.
    respx.get(WEREAD_COVER_URL).mock(
        return_value=httpx.Response(200, json={"errCode": -2012, "errMsg": "登录超时"})
    )
    respx.get(WEREAD_RENEWAL_URL).mock(return_value=httpx.Response(200, text="<html>login</html>"))
    with WeReadClient() as client:
        summary_exp = sync_all(db, client, settings)
    assert summary_exp["status"] == "expired"
    assert len(summary_exp["accounts"]) == 0  # aborted on first account

    articles = db.list_ok_articles("MzA4NDEzNTMyMA==")
    assert len(articles) == 1
    assert "完整正文内容。" in articles[0]["clean_html"]
    assert "https://mmbiz.qpic.cn/mmbiz_jpg/COVER1/0?wx_fmt=jpeg" in articles[0]["clean_html"]

    # Health endpoint returns 503 loudly.
    app = create_app(settings)
    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 503
        body = resp.json()
        assert body["auth_status"] == "expired"
        assert body["articles_count"] == 1

        # Feed still serves cached XML and supports ETag 304.
        feed_resp = client.get("/feed/MzA4NDEzNTMyMA.xml")
        assert feed_resp.status_code == 200
        etag = feed_resp.headers["etag"]
        assert "完整正文内容。" in feed_resp.text

        not_mod = client.get("/feed/MzA4NDEzNTMyMA.xml", headers={"If-None-Match": etag})
        assert not_mod.status_code == 304

        opml_resp = client.get("/opml.xml")
        assert opml_resp.status_code == 200
        assert "/feed/MzA4NDEzNTMyMA.xml" in opml_resp.text


def test_admin_api_disabled_by_default_and_protected_when_enabled(tmp_path: Path):
    settings_off = _make_settings(tmp_path, admin_token="")
    with TestClient(create_app(settings_off)) as client:
        assert client.post("/admin/auth", json={"cookie": "wr_vid=1; wr_skey=2"}).status_code == 403
        ui = client.get("/admin/ui")
        assert "const ANONYMOUS_ADMIN = false;" in ui.text
        assert "localStorage" in ui.text
        assert "sessionStorage" not in ui.text

    settings_anon = _make_settings(tmp_path, admin_token="", allow_anonymous_admin=True)
    with TestClient(create_app(settings_anon)) as client:
        assert client.get("/admin/accounts").status_code == 200
        assert client.post("/admin/auth", json={"cookie": "wr_vid=1; wr_skey=2"}).status_code == 200
        ui = client.get("/admin/ui")
        assert "const ANONYMOUS_ADMIN = true;" in ui.text

    # When ADMIN_TOKEN is set, it always takes precedence over allow_anonymous_admin.
    settings_on = _make_settings(
        tmp_path, admin_token="super-secret-token", allow_anonymous_admin=True
    )
    with TestClient(create_app(settings_on)) as client:
        assert client.post("/admin/auth", json={"cookie": "wr_vid=1; wr_skey=2"}).status_code == 401
        assert "const ANONYMOUS_ADMIN = false;" in client.get("/admin/ui").text
        ok = client.post(
            "/admin/auth",
            json={"cookie": "wr_vid=1; wr_skey=new_key"},
            headers={"X-Admin-Token": "super-secret-token"},
        )
        assert ok.status_code == 200
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["auth_status"] == "ok"


def test_reclean_from_stored_raw_html(tmp_path: Path):
    db = Database(tmp_path / "reclean.db")
    db.upsert_account("MzA4NDEzNTMyMA==", "MzA4NDEzNTMyMA", "测试号", "essay")
    db.upsert_article(
        biz="MzA4NDEzNTMyMA==",
        guid="g1",
        canonical_url="https://mp.weixin.qq.com/s/1",
        title="旧文章",
        author="测试号",
        published_at=1735056000,
        raw_meta_json='{"cover": {"pic": "https://mmbiz.qpic.cn/mmbiz_jpg/OLD_COVER/0?wx_fmt=jpeg"}}',
        raw_html=(
            '<div id="js_content">'
            "<section>第一段</section><section>第二段</section><p>点个在看</p>"
            "</div>"
        ),
        clean_html="<p>旧清洗结果</p>",
        fetch_status="ok",
    )
    rows = db.list_articles_for_reclean()
    assert len(rows) == 1
    cover_url = extract_cover_url_from_meta(rows[0]["raw_meta_json"])
    new_clean = clean_content_fragment(rows[0]["raw_html"], cover_url=cover_url)
    db.update_article_clean_html(rows[0]["id"], new_clean)
    saved = db.list_ok_articles("MzA4NDEzNTMyMA==")[0]
    assert "<p>第一段</p>" in saved["clean_html"]
    assert "<p>第二段</p>" in saved["clean_html"]
    assert "<section" not in saved["clean_html"]
    assert "https://mmbiz.qpic.cn/mmbiz_jpg/OLD_COVER/0?wx_fmt=jpeg" in saved["clean_html"]
    assert "点个在看" not in saved["clean_html"]
    assert saved["fetched_at"] is not None


def test_admin_ui_and_account_check_create_flow(tmp_path: Path):
    settings = _make_settings(tmp_path, admin_token="secret-ui-token")
    headers = {"X-Admin-Token": "secret-ui-token"}
    long_url = (
        "https://mp.weixin.qq.com/s?__biz=MzA4NDEzNTMyMA==&mid=2650334962&idx=1&sn=abc123"
    )

    with TestClient(create_app(settings)) as client:
        ui = client.get("/admin/ui")
        assert ui.status_code == 200
        assert "wechat-rss-minimal" in ui.text

        # Without token -> 401
        assert client.post("/admin/accounts/check", json={"input": long_url}).status_code == 401

        # 1. Check before import -> exists=False
        chk1 = client.post("/admin/accounts/check", json={"input": long_url}, headers=headers)
        assert chk1.status_code == 200
        d1 = chk1.json()
        assert d1["exists"] is False
        assert d1["biz"] == "MzA4NDEzNTMyMA=="
        assert d1["feed_url"].endswith("/feed/MzA4NDEzNTMyMA.xml")

        # 2. Create account -> created=True
        crt1 = client.post(
            "/admin/accounts",
            json={"biz": "MzA4NDEzNTMyMA==", "name": "六神磊磊读金庸", "category": "essay"},
            headers=headers,
        )
        assert crt1.status_code == 200
        c1 = crt1.json()
        assert c1["created"] is True
        assert c1["account"]["feed_url"].endswith("/feed/MzA4NDEzNTMyMA.xml")

        # 3. Check again -> exists=True
        chk2 = client.post(
            "/admin/accounts/check", json={"input": "MzA4NDEzNTMyMA=="}, headers=headers
        )
        assert chk2.status_code == 200
        d2 = chk2.json()
        assert d2["exists"] is True
        assert d2["account"]["name"] == "六神磊磊读金庸"

        # 4. Duplicate create -> created=False, does not overwrite
        crt2 = client.post(
            "/admin/accounts",
            json={"biz": "MzA4NDEzNTMyMA==", "name": "其他名字", "category": "news_flash"},
            headers=headers,
        )
        assert crt2.status_code == 200
        c2 = crt2.json()
        assert c2["created"] is False
        assert c2["account"]["name"] == "六神磊磊读金庸"

        # 5. List accounts
        lst = client.get("/admin/accounts", headers=headers)
        assert lst.status_code == 200
        assert len(lst.json()["accounts"]) == 1

        # 6. Auth status (redacted, never leaks raw cookie)
        st1 = client.get("/admin/auth/status", headers=headers)
        assert st1.status_code == 200
        assert st1.json()["status"] == "unconfigured"
        client.post(
            "/admin/auth",
            json={"cookie": "wr_vid=123; wr_skey=secret_abc; wr_rt=rt_xyz"},
            headers=headers,
        )
        st2 = client.get("/admin/auth/status", headers=headers)
        assert st2.status_code == 200
        st2_json = st2.json()
        assert st2_json["status"] == "ok"
        assert st2_json["has_wr_vid"] is True
        assert st2_json["has_wr_skey"] is True
        assert st2_json["has_wr_rt"] is True
        assert "secret_abc" not in str(st2_json)

        # 7. Batch import supports space-separated, newline-separated, and CSV lines,
        #    with universal default category "WeChat" and custom categories allowed.
        batch_lines = (
            "MzA4NDEzNTMyMA== https://mp.weixin.qq.com/s?__biz=MzI1OTAwNDc1MA==&mid=1&idx=1&sn=x\n"
            "MzA5NTQ0NjU3Mw==,自定义名称号,科技"
        )
        b_ok = client.post(
            "/admin/accounts/batch",
            json={"lines": batch_lines},
            headers=headers,
        )
        assert b_ok.status_code == 200
        bd = b_ok.json()
        assert bd["total"] == 3
        assert bd["created_count"] == 2
        assert bd["existed_count"] == 1
        assert bd["error_count"] == 0
        assert "<opml" in bd["batch_opml_xml"]
        assert "自定义名称号" in bd["batch_opml_xml"]
        assert 'title="WeChat"' in bd["batch_opml_xml"]
        assert 'title="科技"' in bd["batch_opml_xml"]

        # 8. Rename account via PATCH /admin/accounts/{slug}
        ren = client.patch(
            "/admin/accounts/MzI1OTAwNDc1MA",
            json={"name": "新名字测试号"},
            headers=headers,
        )
        assert ren.status_code == 200
        assert ren.json()["account"]["name"] == "新名字测试号"
        missing_ren = client.patch(
            "/admin/accounts/nonexistent",
            json={"name": "x"},
            headers=headers,
        )
        assert missing_ren.status_code == 404

        # 9. Batch import > 50 items rejected with 400
        too_many = " ".join(["MzA4NDEzNTMyMA==" for _ in range(51)])
        b_err = client.post(
            "/admin/accounts/batch",
            json={"lines": too_many},
            headers=headers,
        )
        assert b_err.status_code == 400


@respx.mock
def test_auth_refresh_endpoint_and_auto_rename_from_cover(tmp_path: Path):
    settings = _make_settings(tmp_path, admin_token="secret-refresh-token")
    headers = {"X-Admin-Token": "secret-refresh-token"}
    db = Database(settings.db_path)
    db.set_auth("wr_vid=1001; wr_skey=old_key; wr_rt=rt1")
    db.upsert_account("MzA4NDEzNTMyMA==", "MzA4NDEzNTMyMA", "公众号_MzA4NDEz")

    respx.get(WEREAD_RENEWAL_URL).mock(
        return_value=httpx.Response(
            200,
            headers=[("Set-Cookie", "wr_skey=renewed_key_99; Path=/; HttpOnly")],
            text="<html>shelf</html>",
        )
    )
    respx.get(WEREAD_COVER_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "name": "真实公众号名",
                "reviewId": "r_auto_rename_1",
                "title": "自动改名测试文",
                "url": "https://mp.weixin.qq.com/s/auto_rename_1",
            },
        )
    )
    respx.get(WEREAD_CONTENT_URL).mock(
        return_value=httpx.Response(
            200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            text=(
                '<html><script>var ct="1735056000";</script>'
                '<body><div id="js_content"><p>正文</p></div></body></html>'
            ),
        )
    )

    with TestClient(create_app(settings)) as client:
        ref = client.post("/admin/auth/refresh", headers=headers)
        assert ref.status_code == 200
        assert "wr_skey" in ref.json()["refreshed_keys"]
        assert "wr_skey=renewed_key_99" in db.get_auth()["cookie"]

        sync_resp = client.post("/admin/sync?slug=MzA4NDEzNTMyMA", headers=headers)
        assert sync_resp.status_code == 200
        assert sync_resp.json()["status"] == "ok"

    updated = db.get_account_by_slug("MzA4NDEzNTMyMA")
    assert updated is not None
    assert updated["name"] == "真实公众号名"


def test_sync_times_parsing_and_next_run_calculation(tmp_path: Path):
    from datetime import datetime

    import pytest

    from wechat_rss_minimal.app import _seconds_until_next_sync_time
    from wechat_rss_minimal.config import TZ_SHANGHAI, Settings

    cfg = Settings(db_path=str(tmp_path / "t.db"), sync_times="12:00, 24:00, 00:00")
    times = cfg.parsed_sync_times()
    assert times == [(0, 0), (12, 0)]

    # At 10:30 -> next is today 12:00 (5400s)
    wait1, next1 = _seconds_until_next_sync_time(
        times, now=datetime(2026, 12, 27, 10, 30, 0, tzinfo=TZ_SHANGHAI)
    )
    assert next1 == datetime(2026, 12, 27, 12, 0, 0, tzinfo=TZ_SHANGHAI)
    assert wait1 == 5400.0

    # At 12:00:00 -> next is tomorrow 00:00 (12h = 43200s)
    wait2, next2 = _seconds_until_next_sync_time(
        times, now=datetime(2026, 12, 27, 12, 0, 0, tzinfo=TZ_SHANGHAI)
    )
    assert next2 == datetime(2026, 12, 28, 0, 0, 0, tzinfo=TZ_SHANGHAI)
    assert wait2 == 43200.0

    bad = Settings(db_path=str(tmp_path / "t.db"), sync_times="25:99")
    with pytest.raises(ValueError, match="Invalid SYNC_TIMES"):
        bad.parsed_sync_times()
