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
        long_pause_max=0.0,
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
        # Unnamed account falls back to slug[:8] without redundant "公众号_" prefix
        unnamed_row = next(
            r
            for r in bd["results"]
            if r["status"] == "created" and r["account"]["slug"] == "MzI1OTAwNDc1MA"
        )
        assert unnamed_row["account"]["name"] == "MzI1OTAw"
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
    db.upsert_account("MzA4NDEzNTMyMA==", "MzA4NDEzNTMyMA", "MzA4NDEz")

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


def test_quiet_hours_and_per_account_due_scheduling(tmp_path: Path):
    from datetime import datetime

    import pytest

    from wechat_rss_minimal.app import (
        _compute_due_accounts_and_wait,
        _is_in_quiet_hours,
        _seconds_until_quiet_end,
    )
    from wechat_rss_minimal.config import TZ_SHANGHAI, Settings

    # Same-day and overnight quiet hours parsing
    q_same = Settings(
        db_path=str(tmp_path / "q1.db"), quiet_hours="01:00-07:30"
    ).parsed_quiet_hours()
    assert q_same == (60, 450)
    assert _is_in_quiet_hours(datetime(2026, 12, 28, 3, 0, tzinfo=TZ_SHANGHAI), q_same) is True
    assert _is_in_quiet_hours(datetime(2026, 12, 28, 7, 30, tzinfo=TZ_SHANGHAI), q_same) is False
    assert (
        _seconds_until_quiet_end(datetime(2026, 12, 28, 6, 30, tzinfo=TZ_SHANGHAI), q_same)
        == 3600.0
    )

    q_over = Settings(
        db_path=str(tmp_path / "q2.db"), quiet_hours="23:30-07:00"
    ).parsed_quiet_hours()
    assert q_over == (1410, 420)
    assert _is_in_quiet_hours(datetime(2026, 12, 28, 23, 45, tzinfo=TZ_SHANGHAI), q_over) is True
    assert _is_in_quiet_hours(datetime(2026, 12, 28, 6, 59, tzinfo=TZ_SHANGHAI), q_over) is True
    assert _is_in_quiet_hours(datetime(2026, 12, 28, 12, 0, tzinfo=TZ_SHANGHAI), q_over) is False
    assert (
        _seconds_until_quiet_end(datetime(2026, 12, 28, 23, 30, tzinfo=TZ_SHANGHAI), q_over)
        == 7.5 * 3600.0
    )

    with pytest.raises(ValueError, match="Invalid QUIET_HOURS"):
        Settings(db_path=str(tmp_path / "q3.db"), quiet_hours="02:00-02:00").parsed_quiet_hours()

    # Mixed default (6h) and custom (2h) accounts
    cfg = Settings(
        db_path=str(tmp_path / "s.db"),
        sync_interval_hours=6.0,
        quiet_hours="00:30-07:30",
    )
    now = datetime(2026, 12, 28, 12, 0, 0, tzinfo=TZ_SHANGHAI)
    now_ts = int(now.timestamp())
    accounts = [
        {"biz": "biz_default", "sync_interval_hours": None, "last_synced_at": now_ts - 3 * 3600},
        {"biz": "biz_fast_due", "sync_interval_hours": 2.0, "last_synced_at": now_ts - 2 * 3600},
        {"biz": "biz_fast_wait", "sync_interval_hours": 2.0, "last_synced_at": now_ts - 3600},
    ]
    due, wait_s, _ = _compute_due_accounts_and_wait(accounts, cfg, now=now)
    assert due == ["biz_fast_due"]
    assert wait_s == 3600.0

    # Quiet hours defers all accounts
    quiet_now = datetime(2026, 12, 28, 2, 0, 0, tzinfo=TZ_SHANGHAI)
    due_q, wait_q, _ = _compute_due_accounts_and_wait(accounts, cfg, now=quiet_now)
    assert due_q == []
    assert wait_q == 5.5 * 3600.0


@respx.mock
def test_per_account_interval_patch_migration_and_only_bizs_sync(tmp_path: Path):
    import sqlite3

    # Verify idempotent migration on legacy accounts table without sync_interval_hours
    legacy_db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(legacy_db_path))
    conn.execute(
        """
        CREATE TABLE accounts (
            biz TEXT PRIMARY KEY,
            slug TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'WeChat',
            enabled INTEGER NOT NULL DEFAULT 1,
            last_synced_at INTEGER,
            last_error TEXT,
            created_at INTEGER NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()

    migrated = Database(legacy_db_path)
    migrated.upsert_account("MzA4NDEzNTMyMA==", "MzA4NDEzNTMyMA", "旧号")
    migrated.update_account_sync_interval("MzA4NDEzNTMyMA==", 2.0)
    assert migrated.get_account_by_slug("MzA4NDEzNTMyMA")["sync_interval_hours"] == 2.0

    # Verify PATCH API validation + setting + resetting to null
    settings = _make_settings(tmp_path, admin_token="freq-token")
    headers = {"X-Admin-Token": "freq-token"}
    db = Database(settings.db_path)
    db.upsert_account("MzA4NDEzNTMyMA==", "MzA4NDEzNTMyMA", "高频号")
    db.upsert_account("MzA5NTQ0NjU3Mw==", "MzA5NTQ0NjU3Mw", "普通号")
    db.set_auth("wr_vid=1001; wr_skey=skey; wr_rt=rt")

    with TestClient(create_app(settings)) as client:
        assert (
            client.patch("/admin/accounts/MzA4NDEzNTMyMA", json={}, headers=headers).status_code
            == 400
        )
        # Invalid interval with name must not partially rename the account.
        assert (
            client.patch(
                "/admin/accounts/MzA4NDEzNTMyMA",
                json={"name": "不应生效", "sync_interval_hours": 0.1},
                headers=headers,
            ).status_code
            == 400
        )
        assert db.get_account_by_slug("MzA4NDEzNTMyMA")["name"] == "高频号"
        assert (
            client.patch(
                "/admin/accounts/MzA4NDEzNTMyMA",
                json={"sync_interval_hours": 0.1},
                headers=headers,
            ).status_code
            == 400
        )
        assert (
            client.patch(
                "/admin/accounts/MzA4NDEzNTMyMA",
                json={"sync_interval_hours": 200},
                headers=headers,
            ).status_code
            == 400
        )
        p1 = client.patch(
            "/admin/accounts/MzA4NDEzNTMyMA",
            json={"sync_interval_hours": 2},
            headers=headers,
        )
        assert p1.status_code == 200
        assert p1.json()["account"]["sync_interval_hours"] == 2.0

        p2 = client.patch(
            "/admin/accounts/MzA4NDEzNTMyMA",
            json={"sync_interval_hours": None},
            headers=headers,
        )
        assert p2.status_code == 200
        assert p2.json()["account"]["sync_interval_hours"] is None

        ui = client.get("/admin/ui")
        assert "data-freq-slug" in ui.text

    # Verify sync_all(only_bizs=...) syncs only targeted account
    cover_route = respx.get(WEREAD_COVER_URL).mock(
        return_value=httpx.Response(
            200,
            json={"reviewId": "r_only_1", "title": "只抓这一个", "url": "https://mp.weixin.qq.com/s/only1"},
        )
    )
    respx.get(WEREAD_CONTENT_URL).mock(
        return_value=httpx.Response(
            200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            text=(
                '<html><script>var ct="1735056000";</script>'
                '<body><div id="js_content"><p>内容</p></div></body></html>'
            ),
        )
    )
    with WeReadClient() as wx:
        res = sync_all(db, wx, settings, only_bizs={"MzA4NDEzNTMyMA=="})
    assert res["status"] == "ok"
    assert len(res["accounts"]) == 1
    assert res["accounts"][0]["biz"] == "MzA4NDEzNTMyMA=="
    assert cover_route.call_count == 1


def test_runtime_settings_api_persists_and_applies_to_rss_and_opml(tmp_path: Path):
    settings = _make_settings(tmp_path, admin_token="settings-token")
    headers = {"X-Admin-Token": "settings-token"}
    db = Database(settings.db_path)
    db.upsert_account("MzA4NDEzNTMyMA==", "MzA4NDEzNTMyMA", "测试号")

    with TestClient(create_app(settings)) as client:
        # Default quiet_hours is 00:30-07:30
        g1 = client.get("/admin/settings", headers=headers)
        assert g1.status_code == 200
        g1_data = g1.json()
        assert g1_data["sync_interval_hours"] == 6.0
        assert g1_data["quiet_hours"] == "00:30-07:30"
        assert g1_data["feed_title_prefix"] == "公众号-"
        assert g1_data["scheduler_enabled"] is False
        assert isinstance(g1_data["in_quiet_hours"], bool)
        assert g1_data["last_sync_at"] is None

        # Invalid interval or quiet hours rejected
        assert (
            client.put(
                "/admin/settings",
                json={"sync_interval_hours": 0.1, "quiet_hours": "", "feed_title_prefix": ""},
                headers=headers,
            ).status_code
            == 400
        )
        assert (
            client.put(
                "/admin/settings",
                json={
                    "sync_interval_hours": 4,
                    "quiet_hours": "bad-format",
                    "feed_title_prefix": "",
                },
                headers=headers,
            ).status_code
            == 400
        )

        # Valid update persists and immediately updates /feed/*.xml and /opml.xml
        u1 = client.put(
            "/admin/settings",
            json={
                "sync_interval_hours": 3.5,
                "quiet_hours": "01:00-06:30",
                "feed_title_prefix": "",
            },
            headers=headers,
        )
        assert u1.status_code == 200
        u1_data = u1.json()
        assert u1_data["sync_interval_hours"] == 3.5
        assert u1_data["quiet_hours"] == "01:00-06:30"
        assert u1_data["feed_title_prefix"] == ""
        assert u1_data["scheduler_enabled"] is False
        assert isinstance(u1_data["in_quiet_hours"], bool)
        assert u1_data["last_sync_at"] is None

        feed_xml = client.get("/feed/MzA4NDEzNTMyMA.xml").text
        assert "<title>测试号</title>" in feed_xml
        assert "公众号-测试号" not in feed_xml
        opml_xml = client.get("/opml.xml").text
        assert 'title="测试号"' in opml_xml

        ui = client.get("/admin/ui")
        assert "settingIntervalInput" in ui.text
        assert "静默时段" in ui.text

    # Persists across app restarts (same SQLite DB)
    db.set_last_sync_at(1735056000)
    with TestClient(create_app(settings)) as client2:
        g2 = client2.get("/admin/settings", headers=headers)
        assert g2.status_code == 200
        assert g2.json()["sync_interval_hours"] == 3.5
        assert g2.json()["quiet_hours"] == "01:00-06:30"
        assert g2.json()["feed_title_prefix"] == ""
        assert g2.json()["last_sync_at"] == 1735056000


def test_delete_account_cascades_and_admin_ui_ux_elements(tmp_path: Path):
    settings = _make_settings(tmp_path, admin_token="ux-token")
    headers = {"X-Admin-Token": "ux-token"}
    db = Database(settings.db_path)
    db.upsert_account("MzA4NDEzNTMyMA==", "MzA4NDEzNTMyMA", "待删号")
    db.mark_account_synced("MzA4NDEzNTMyMA==", error="mock timeout")
    db.upsert_article(
        biz="MzA4NDEzNTMyMA==",
        guid="g_del_1",
        canonical_url="https://mp.weixin.qq.com/s/del1",
        title="随号删除的文章",
        author="作者",
        published_at=1735056000,
        raw_meta_json="{}",
        raw_html="<p>hi</p>",
        clean_html="<p>hi</p>",
        fetch_status="ok",
    )

    with TestClient(create_app(settings)) as client:
        listed = client.get("/admin/accounts", headers=headers)
        assert listed.status_code == 200
        acc = listed.json()["accounts"][0]
        assert acc["last_error"] == "mock timeout"
        assert acc["article_count"] == 1

        # Unknown slug returns 404
        assert client.delete("/admin/accounts/doesnotexist", headers=headers).status_code == 404

        # Deleting removes account and cascades articles
        deleted = client.delete("/admin/accounts/MzA4NDEzNTMyMA", headers=headers)
        assert deleted.status_code == 200
        assert deleted.json() == {
            "deleted": True,
            "slug": "MzA4NDEzNTMyMA",
            "biz": "MzA4NDEzNTMyMA==",
        }
        assert db.get_account_by_slug("MzA4NDEzNTMyMA") is None
        assert db.list_ok_articles("MzA4NDEzNTMyMA==") == []

        # UI contains split modals, theme toggle, toast, status strip, and no native dialogs
        ui = client.get("/admin/ui").text
        for needle in (
            "tokenModal",
            "cookieModal",
            "settingsModal",
            "themeToggleBtn",
            "toastContainer",
            "schedulerStatusStrip",
            "data-delete-slug",
            "data-row-sync-slug",
            "singleResultName",
        ):
            assert needle in ui
        assert "立即抓取 1 篇" not in ui
        assert "prompt(" not in ui
        assert "confirm(" not in ui
        assert "alert(" not in ui


@respx.mock
def test_sync_logs_publish_to_fetch_lag_and_min_weread_lag(tmp_path: Path, caplog):
    import logging
    import time

    from wechat_rss_minimal.sync import _format_interval_label, _format_lag

    assert _format_lag(45) == "45s"
    assert _format_lag(900) == "15m"
    assert _format_lag(5100) == "1h25m"
    assert _format_lag(90000) == "1d1h"

    settings = _make_settings(tmp_path)
    assert _format_interval_label({"sync_interval_hours": 2.0}, settings) == "2h(custom)"
    assert _format_interval_label({"sync_interval_hours": 1.5}, settings) == "1.5h(custom)"
    assert (
        _format_interval_label({}, settings.model_copy(update={"sync_interval_hours": 4.0}))
        == "4h(default)"
    )
    db = Database(settings.db_path)
    db.set_auth("wr_vid=1; wr_skey=k1; wr_rt=r1")
    db.upsert_account("MzA4NDEzNTMyMA==", "MzA4NDEzNTMyMA", "南方周末")

    now = int(time.time())
    pub_ts = now - 7200  # published 2h ago
    prev_sync_ts = now - 1800  # last checked 30m ago -> weread_lag >= 1h30m
    with db.connect() as conn:
        conn.execute(
            "UPDATE accounts SET last_synced_at = ? WHERE biz = ?",
            (prev_sync_ts, "MzA4NDEzNTMyMA=="),
        )

    respx.get(WEREAD_COVER_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "name": "南方周末",
                "reviewId": "r_lag_1",
                "title": "延迟测试文",
                "url": "https://mp.weixin.qq.com/s/lag_1",
            },
        )
    )
    respx.get(WEREAD_CONTENT_URL).mock(
        return_value=httpx.Response(
            200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            text=(
                f'<html><script>var ct="{pub_ts}";</script>'
                '<body><div id="js_content"><p>正文内容</p></div></body></html>'
            ),
        )
    )

    with caplog.at_level(logging.INFO, logger="wechat_rss_minimal.sync"):
        with WeReadClient() as client:
            res = sync_all(db, client, settings)

    assert res["status"] == "ok"
    saved_logs = [r.message for r in caplog.records if "Saved article:" in r.message]
    assert len(saved_logs) == 1
    assert "[南方周末] 延迟测试文" in saved_logs[0]
    assert "pub=" in saved_logs[0]
    assert "fetched=" in saved_logs[0]
    assert "lag=2h" in saved_logs[0]
    assert "weread_lag>=1h30m" in saved_logs[0]
    assert "interval=6h(default)" in saved_logs[0]


def test_admin_accounts_exposes_latest_lag_and_ui_updates(tmp_path: Path):
    settings = _make_settings(tmp_path, admin_token="lag-ui-token")
    headers = {"X-Admin-Token": "lag-ui-token"}
    db = Database(settings.db_path)
    db.upsert_account("MzA4NDEzNTMyMA==", "MzA4NDEzNTMyMA", "南方周末")
    db.upsert_article(
        biz="MzA4NDEzNTMyMA==",
        guid="g_lag_old",
        canonical_url="https://mp.weixin.qq.com/s/lag_old",
        title="旧文",
        author="作者",
        published_at=1735000000,
        raw_meta_json="{}",
        raw_html="<p>old</p>",
        clean_html="<p>old</p>",
        fetch_status="ok",
    )
    db.upsert_article(
        biz="MzA4NDEzNTMyMA==",
        guid="g_lag_new",
        canonical_url="https://mp.weixin.qq.com/s/lag_new",
        title="新文",
        author="作者",
        published_at=1735056000,
        raw_meta_json="{}",
        raw_html="<p>new</p>",
        clean_html="<p>new</p>",
        fetch_status="ok",
    )
    with db.connect() as conn:
        conn.execute(
            "UPDATE articles SET fetched_at = ? WHERE guid = ?",
            (1735003600, "g_lag_old"),
        )
        conn.execute(
            "UPDATE articles SET fetched_at = ? WHERE guid = ?",
            (1735061400, "g_lag_new"),  # lag = 5400s (1h30m)
        )

    with TestClient(create_app(settings)) as client:
        listed = client.get("/admin/accounts", headers=headers)
        assert listed.status_code == 200
        acc = listed.json()["accounts"][0]
        assert acc["latest_published_at"] == 1735056000
        assert acc["latest_fetched_at"] == 1735061400
        assert acc["latest_lag_seconds"] == 5400

        patched = client.patch(
            "/admin/accounts/MzA4NDEzNTMyMA",
            json={"name": "南方周末改名"},
            headers=headers,
        )
        assert patched.status_code == 200
        p_acc = patched.json()["account"]
        assert p_acc["latest_published_at"] == 1735056000
        assert p_acc["latest_fetched_at"] == 1735061400
        assert p_acc["latest_lag_seconds"] == 5400

        ui = client.get("/admin/ui").text
        assert "acc-name-btn" in ui
        assert "formatLag" in ui
        assert "最新一篇在发文后" in ui
        assert "truncateBiz" not in ui
        assert ">改名</button>" not in ui


@respx.mock
def test_batch_import_auto_sync_queues_only_zero_article_accounts(tmp_path: Path):
    import time

    from wechat_rss_minimal.url_utils import biz_to_mp_wxs

    settings = _make_settings(tmp_path, admin_token="batch-bg-token")
    headers = {"X-Admin-Token": "batch-bg-token"}
    db = Database(settings.db_path)
    db.set_auth("wr_vid=1; wr_skey=k1; wr_rt=r1")

    biz_with_art = "MzA4NDEzNTMyMA=="  # already subscribed, 1 article -> MUST be skipped
    biz_zero_art = "MzI1OTAwNDc1MA=="  # already subscribed, 0 articles -> MUST be synced
    biz_brand_new = "MzA5NTQ0NjU3Mw=="  # brand new -> MUST be synced

    db.upsert_account(biz_with_art, "MzA4NDEzNTMyMA", "已有文章号")
    db.upsert_article(
        biz=biz_with_art,
        guid="g_existing_1",
        canonical_url="https://mp.weixin.qq.com/s/existing_1",
        title="旧文",
        author="作者",
        published_at=1735056000,
        raw_meta_json="{}",
        raw_html="<p>old</p>",
        clean_html="<p>old</p>",
        fetch_status="ok",
    )
    db.upsert_account(biz_zero_art, "MzI1OTAwNDc1MA", "MzI1OTAw")

    book_names = {
        biz_to_mp_wxs(biz_zero_art): "零篇补抓号",
        biz_to_mp_wxs(biz_brand_new): "全新导入号",
    }
    requested_books: list[str] = []

    def _cover_handler(request: httpx.Request) -> httpx.Response:
        book_id = request.url.params.get("bookId", "")
        requested_books.append(book_id)
        return httpx.Response(
            200,
            json={
                "name": book_names.get(book_id, "未知"),
                "reviewId": f"rev_{book_id}",
                "title": f"文章_{book_id}",
                "url": f"https://mp.weixin.qq.com/s/{book_id}",
            },
        )

    respx.get(WEREAD_COVER_URL).mock(side_effect=_cover_handler)
    respx.get(WEREAD_CONTENT_URL).mock(
        return_value=httpx.Response(
            200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            text=(
                '<html><script>var ct="1735056000";</script>'
                '<body><div id="js_content"><p>正文内容</p></div></body></html>'
            ),
        )
    )

    with TestClient(create_app(settings)) as client:
        st_before = client.get("/admin/settings", headers=headers)
        assert st_before.status_code == 200
        assert st_before.json()["bg_sync_pending"] == 0

        resp = client.post(
            "/admin/accounts/batch",
            json={
                "lines": f"{biz_with_art} {biz_zero_art} {biz_brand_new}",
                "auto_sync": True,
            },
            headers=headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 3
        assert body["created_count"] == 1
        assert body["existed_count"] == 2
        assert body["queued_sync_count"] == 2

        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            st = client.get("/admin/settings", headers=headers).json()
            if st["bg_sync_pending"] == 0 and len(requested_books) >= 2:
                break
            time.sleep(0.05)

        ui = client.get("/admin/ui").text
        assert "auto_sync: true" in ui
        assert "startBgSyncPolling" in ui

    assert set(requested_books) == set(book_names.keys())
    assert biz_to_mp_wxs(biz_with_art) not in requested_books
    assert db.get_account_by_biz(biz_zero_art)["name"] == "零篇补抓号"
    assert db.get_account_by_biz(biz_brand_new)["name"] == "全新导入号"
    assert len(db.list_ok_articles(biz_zero_art)) == 1
    assert len(db.list_ok_articles(biz_brand_new)) == 1


def test_admin_ui_foundry_mode_is_opt_in(tmp_path: Path) -> None:
    db_path = str(tmp_path / "test.db")
    settings = Settings(db_path=db_path, admin_token="secret-token")

    with TestClient(create_app(settings)) as client:
        default_html = client.get("http://localhost:8090/admin/ui").text
        assert "--brand-bg:" in default_html
        assert "foundry-bridge.js" not in default_html
        assert "fonts.googleapis.com" not in default_html

        remote_foundry_html = client.get("http://nas.local:8090/admin/ui?foundry=1").text
        assert "foundry-bridge.js" not in remote_foundry_html
        assert "fonts.googleapis.com" not in remote_foundry_html

        foundry_html = client.get("http://localhost:8090/admin/ui?foundry=1").text
        assert "--brand-bg:" in foundry_html
        assert "http://localhost:3000/foundry-bridge.js" in foundry_html
        assert "window.self !== window.top" in foundry_html
        assert "fonts.googleapis.com" in foundry_html
