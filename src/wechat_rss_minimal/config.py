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
    # Optional comma-separated daily sync times in Asia/Shanghai (e.g. "12:00,00:00").
    # When set, overrides sync_interval_hours for accounts using the global schedule.
    sync_times: str = ""
    # Random jitter (minutes) added to each scheduled wake-up to avoid robotic fixed timing.
    sync_jitter_minutes: float = 10.0
    # Optional quiet hours in Asia/Shanghai (e.g. "00:30-07:30"); empty disables quiet hours.
    quiet_hours: str = "00:30-07:30"
    # WeRead /api/mp/cover incremental mode returns the latest 1 article per account.
    max_articles_per_sync: int = 1
    max_feed_items: int = 50

    request_delay_min: float = 5.0
    request_delay_max: float = 10.0
    article_delay_min: float = 3.0
    article_delay_max: float = 6.0
    # Occasional longer pause after every N accounts to break uniform bot-like pacing.
    long_pause_every_min: int = 8
    long_pause_every_max: int = 12
    long_pause_min: float = 20.0
    long_pause_max: float = 45.0

    # Empty means admin HTTP write endpoints are disabled unless allow_anonymous_admin=True.
    admin_token: str = ""
    # Explicitly allow /admin/* without ADMIN_TOKEN (for trusted LAN/localhost deployments only).
    allow_anonymous_admin: bool = False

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

    def parsed_sync_times(self) -> list[tuple[int, int]]:
        """Parse SYNC_TIMES (e.g. '12:00,00:00' or '24:00') into sorted unique (hour, minute)."""
        raw = self.sync_times.strip()
        if not raw:
            return []
        result: set[tuple[int, int]] = set()
        for part in raw.split(","):
            item = part.strip()
            if not item:
                continue
            pieces = item.split(":")
            if len(pieces) != 2 or not pieces[0].isdigit() or not pieces[1].isdigit():
                raise ValueError(f"Invalid SYNC_TIMES entry {item!r}; expected HH:MM")
            hour, minute = int(pieces[0]), int(pieces[1])
            if hour == 24 and minute == 0:
                hour = 0
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                raise ValueError(f"Invalid SYNC_TIMES entry {item!r}; out of range")
            result.add((hour, minute))
        return sorted(result)

    def parsed_quiet_hours(self) -> tuple[int, int] | None:
        """Parse QUIET_HOURS (e.g. '00:30-07:30' or '23:30-07:00') into (start_min, end_min)."""
        raw = self.quiet_hours.strip()
        if not raw:
            return None
        parts = [p.strip() for p in raw.split("-")]
        if len(parts) != 2:
            raise ValueError(f"Invalid QUIET_HOURS {raw!r}; expected HH:MM-HH:MM")
        mins: list[int] = []
        for part in parts:
            pieces = part.split(":")
            if len(pieces) != 2 or not pieces[0].isdigit() or not pieces[1].isdigit():
                raise ValueError(f"Invalid QUIET_HOURS {raw!r}; expected HH:MM-HH:MM")
            hour, minute = int(pieces[0]), int(pieces[1])
            if hour == 24 and minute == 0:
                hour = 0
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                raise ValueError(f"Invalid QUIET_HOURS {raw!r}; time out of range")
            mins.append(hour * 60 + minute)
        if mins[0] == mins[1]:
            raise ValueError(f"Invalid QUIET_HOURS {raw!r}; start and end cannot be identical")
        return (mins[0], mins[1])
