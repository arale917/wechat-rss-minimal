from __future__ import annotations

from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict

TZ_SHANGHAI = ZoneInfo("Asia/Shanghai")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    db_path: str = "data/wechat_rss.db"
    host: str = "127.0.0.1"
    port: int = 8090
    feed_base_url: str = "http://127.0.0.1:8090"
    feed_title_prefix: str = "公众号-"

    enable_scheduler: bool = True
    sync_interval_hours: float = 6.0
    # WeRead /api/mp/cover incremental mode returns the latest 1 article per account.
    max_articles_per_sync: int = 1
    max_feed_items: int = 50

    request_delay_min: float = 5.0
    request_delay_max: float = 10.0
    article_delay_min: float = 3.0
    article_delay_max: float = 6.0

    # Empty means admin HTTP write endpoints are disabled.
    admin_token: str = ""

    # Optional Miniflux API integration (base URL without /v1).
    miniflux_url: str = ""
    miniflux_token: str = ""

    @property
    def normalized_feed_base_url(self) -> str:
        return self.feed_base_url.rstrip("/")

    @property
    def normalized_miniflux_url(self) -> str:
        url = self.miniflux_url.rstrip("/")
        if url.endswith("/v1"):
            url = url[:-3].rstrip("/")
        return url
