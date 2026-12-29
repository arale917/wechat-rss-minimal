from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS accounts (
    biz TEXT PRIMARY KEY,
    slug TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'WeChat',
    enabled INTEGER NOT NULL DEFAULT 1,
    sync_interval_hours REAL,
    last_synced_at INTEGER,
    last_error TEXT,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    biz TEXT NOT NULL REFERENCES accounts(biz) ON DELETE CASCADE,
    guid TEXT UNIQUE NOT NULL,
    canonical_url TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    author TEXT NOT NULL DEFAULT '',
    published_at INTEGER NOT NULL,
    raw_meta_json TEXT NOT NULL,
    raw_html TEXT NOT NULL DEFAULT '',
    clean_html TEXT NOT NULL DEFAULT '',
    fetch_status TEXT NOT NULL DEFAULT 'pending',
    fetch_error TEXT,
    fetched_at INTEGER,
    created_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_articles_biz_pub
    ON articles(biz, published_at DESC);

CREATE INDEX IF NOT EXISTS idx_articles_status
    ON articles(fetch_status);

CREATE TABLE IF NOT EXISTS system_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at INTEGER NOT NULL
);
"""

VALID_AUTH_STATUSES = {"unconfigured", "ok", "expired", "rate_limited"}


def _now_ts() -> int:
    return int(time.time())


class Database:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(accounts)").fetchall()}
            if "sync_interval_hours" not in cols:
                conn.execute("ALTER TABLE accounts ADD COLUMN sync_interval_hours REAL")

    # --- Accounts ---

    def upsert_account(
        self,
        biz: str,
        slug: str,
        name: str,
        category: str = "WeChat",
        enabled: bool = True,
    ) -> dict[str, Any]:
        now = _now_ts()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO accounts (biz, slug, name, category, enabled, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(biz) DO UPDATE SET
                    slug = excluded.slug,
                    name = excluded.name,
                    category = excluded.category,
                    enabled = excluded.enabled
                """,
                (biz, slug, name, category, 1 if enabled else 0, now),
            )
            row = conn.execute("SELECT * FROM accounts WHERE biz = ?", (biz,)).fetchone()
            return dict(row)

    def list_accounts(self, enabled_only: bool = False) -> list[dict[str, Any]]:
        sql = """
            SELECT a.*,
                   (SELECT COUNT(*) FROM articles ar
                    WHERE ar.biz = a.biz AND ar.fetch_status = 'ok') AS article_count,
                   (SELECT ar.published_at FROM articles ar
                    WHERE ar.biz = a.biz AND ar.fetch_status = 'ok' AND ar.fetched_at IS NOT NULL
                    ORDER BY ar.fetched_at DESC, ar.id DESC LIMIT 1) AS latest_published_at,
                   (SELECT ar.fetched_at FROM articles ar
                    WHERE ar.biz = a.biz AND ar.fetch_status = 'ok' AND ar.fetched_at IS NOT NULL
                    ORDER BY ar.fetched_at DESC, ar.id DESC LIMIT 1) AS latest_fetched_at
            FROM accounts a
        """
        if enabled_only:
            sql += " WHERE a.enabled = 1"
        sql += " ORDER BY a.category, a.name, a.biz"
        with self.connect() as conn:
            return [dict(r) for r in conn.execute(sql).fetchall()]

    def get_account_by_slug(self, slug: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM accounts WHERE slug = ?", (slug,)).fetchone()
            return dict(row) if row else None

    def get_account_by_biz(self, biz: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM accounts WHERE biz = ?", (biz,)).fetchone()
            return dict(row) if row else None

    def rename_account(self, biz: str, name: str) -> dict[str, Any] | None:
        cleaned = name.strip()
        if not cleaned:
            return None
        with self.connect() as conn:
            conn.execute(
                "UPDATE accounts SET name = ? WHERE biz = ?",
                (cleaned, biz),
            )
            row = conn.execute("SELECT * FROM accounts WHERE biz = ?", (biz,)).fetchone()
            return dict(row) if row else None

    def update_account_sync_interval(
        self, biz: str, sync_interval_hours: float | None
    ) -> dict[str, Any] | None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE accounts SET sync_interval_hours = ? WHERE biz = ?",
                (sync_interval_hours, biz),
            )
            row = conn.execute("SELECT * FROM accounts WHERE biz = ?", (biz,)).fetchone()
            return dict(row) if row else None

    def delete_account(self, biz: str) -> bool:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM accounts WHERE biz = ?", (biz,))
            return cur.rowcount > 0

    def mark_account_synced(self, biz: str, error: str | None = None) -> None:
        now = _now_ts()
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE accounts
                SET last_synced_at = ?, last_error = ?
                WHERE biz = ?
                """,
                (now, error, biz),
            )

    # --- Articles ---

    def get_article_status(self, guid: str, canonical_url: str) -> str | None:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT fetch_status FROM articles
                WHERE guid = ? OR canonical_url = ?
                LIMIT 1
                """,
                (guid, canonical_url),
            ).fetchone()
            return str(row["fetch_status"]) if row else None

    def upsert_article(
        self,
        *,
        biz: str,
        guid: str,
        canonical_url: str,
        title: str,
        author: str,
        published_at: int,
        raw_meta_json: str,
        raw_html: str,
        clean_html: str,
        fetch_status: str,
        fetch_error: str | None = None,
    ) -> None:
        now = _now_ts()
        fetched_at = now if fetch_status in ("ok", "failed") else None
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT id, fetch_status FROM articles WHERE guid = ? OR canonical_url = ?",
                (guid, canonical_url),
            ).fetchone()
            if existing is not None:
                # Never overwrite an already-succeeded article with a failed/empty fetch.
                if existing["fetch_status"] == "ok" and fetch_status != "ok":
                    conn.execute(
                        "UPDATE articles SET fetch_error = ? WHERE id = ?",
                        (fetch_error, existing["id"]),
                    )
                    return
                conn.execute(
                    """
                    UPDATE articles
                    SET title = ?, author = ?, published_at = ?,
                        raw_meta_json = ?, raw_html = ?, clean_html = ?,
                        fetch_status = ?, fetch_error = ?, fetched_at = ?
                    WHERE id = ?
                    """,
                    (
                        title,
                        author,
                        published_at,
                        raw_meta_json,
                        raw_html,
                        clean_html,
                        fetch_status,
                        fetch_error,
                        fetched_at,
                        existing["id"],
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO articles (
                        biz, guid, canonical_url, title, author, published_at,
                        raw_meta_json, raw_html, clean_html, fetch_status,
                        fetch_error, fetched_at, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        biz,
                        guid,
                        canonical_url,
                        title,
                        author,
                        published_at,
                        raw_meta_json,
                        raw_html,
                        clean_html,
                        fetch_status,
                        fetch_error,
                        fetched_at,
                        now,
                    ),
                )

    def list_ok_articles(self, biz: str, limit: int = 50) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM articles
                WHERE biz = ? AND fetch_status = 'ok'
                ORDER BY published_at DESC, id DESC
                LIMIT ?
                """,
                (biz, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def list_articles_for_reclean(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, raw_html, raw_meta_json, fetch_status
                FROM articles
                WHERE raw_html != ''
                ORDER BY id ASC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def update_article_clean_html(self, article_id: int, clean_html: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE articles SET clean_html = ?, fetch_status = 'ok', "
                "fetch_error = NULL, fetched_at = ? WHERE id = ?",
                (clean_html, _now_ts(), article_id),
            )

    # --- System state / auth ---

    def set_state(self, key: str, value: str) -> None:
        now = _now_ts()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO system_state (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (key, value, now),
            )

    def get_state(self, key: str, default: str | None = None) -> str | None:
        with self.connect() as conn:
            row = conn.execute("SELECT value FROM system_state WHERE key = ?", (key,)).fetchone()
            return str(row["value"]) if row else default

    def set_auth(self, cookie: str, token: str = "") -> None:
        now_str = str(_now_ts())
        self.set_state("weread_cookie", cookie.strip())
        self.set_state("auth_status", "ok")
        self.set_state("auth_updated_at", now_str)
        self.set_state("auth_last_error", "")

    def update_auth_cookie(self, cookie: str) -> None:
        """Update stored WeRead Cookie in-place after Set-Cookie renewal."""
        cleaned = cookie.strip()
        if not cleaned:
            return
        self.set_state("weread_cookie", cleaned)
        self.set_state("auth_updated_at", str(_now_ts()))

    def get_auth(self) -> dict[str, Any]:
        cookie = self.get_state("weread_cookie", "") or ""
        status = self.get_state("auth_status", "unconfigured") or "unconfigured"
        if not cookie:
            status = "unconfigured"
        updated_at_raw = self.get_state("auth_updated_at")
        return {
            "cookie": cookie,
            "status": status,
            "updated_at": int(updated_at_raw) if updated_at_raw else None,
            "last_error": self.get_state("auth_last_error", "") or None,
        }

    def set_auth_status(self, status: str, error: str | None = None) -> None:
        if status not in VALID_AUTH_STATUSES:
            raise ValueError(f"Invalid auth status: {status}")
        self.set_state("auth_status", status)
        self.set_state("auth_last_error", error or "")

    def set_last_sync_at(self, ts: int | None = None) -> None:
        self.set_state("last_sync_at", str(ts if ts is not None else _now_ts()))

    def get_runtime_settings(self) -> dict[str, Any]:
        raw = self.get_state("runtime_settings")
        if not raw:
            return {}
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except ValueError:
            return {}

    def set_runtime_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        merged = self.get_runtime_settings()
        merged.update(updates)
        self.set_state("runtime_settings", json.dumps(merged, ensure_ascii=False))
        return merged

    def get_health_summary(self) -> dict[str, Any]:
        auth = self.get_auth()
        last_sync_raw = self.get_state("last_sync_at")
        with self.connect() as conn:
            accounts_count = conn.execute(
                "SELECT COUNT(*) FROM accounts WHERE enabled = 1"
            ).fetchone()[0]
            articles_count = conn.execute(
                "SELECT COUNT(*) FROM articles WHERE fetch_status = 'ok'"
            ).fetchone()[0]
            failed_count = conn.execute(
                "SELECT COUNT(*) FROM articles WHERE fetch_status = 'failed'"
            ).fetchone()[0]

        auth_status = auth["status"]
        if auth_status in ("expired", "rate_limited"):
            overall = "degraded"
        elif auth_status == "unconfigured":
            overall = "unconfigured"
        else:
            overall = "ok"

        return {
            "status": overall,
            "auth_status": auth_status,
            "auth_updated_at": auth["updated_at"],
            "auth_last_error": auth["last_error"],
            "accounts_count": accounts_count,
            "articles_count": articles_count,
            "failed_articles_count": failed_count,
            "last_sync_at": int(last_sync_raw) if last_sync_raw else None,
        }
