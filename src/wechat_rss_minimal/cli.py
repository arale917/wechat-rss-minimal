from __future__ import annotations

import csv
import json
import logging
import sys
from pathlib import Path

import httpx
import typer
import uvicorn

from wechat_rss_minimal.app import create_app
from wechat_rss_minimal.cleaner import (
    ArticleFetchError,
    clean_content_fragment,
    extract_cover_url_from_meta,
)
from wechat_rss_minimal.config import Settings
from wechat_rss_minimal.db import Database
from wechat_rss_minimal.sync import sync_all
from wechat_rss_minimal.url_utils import biz_to_slug, resolve_account_from_url
from wechat_rss_minimal.weread_client import (
    RateLimitError,
    WeReadClient,
    parse_cookie_string,
    sanitize_cookie_header,
)

app = typer.Typer(
    name="wechat-rss",
    help="Minimal WeChat Official Account to RSS/OPML service (via WeRead).",
    no_args_is_help=True,
)
auth_app = typer.Typer(help="Manage WeRead (weread.qq.com) Cookie credentials.")
app.add_typer(auth_app, name="auth")


def _setup_logging(verbose: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # Never let httpcore/httpx DEBUG logs print Cookie or Set-Cookie headers.
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)


def _get_settings() -> Settings:
    return Settings()


def _parse_import_file(path: Path, default_category: str) -> list[dict[str, str]]:
    """Parse either plain URL lines or CSV (biz_or_url,name,category)."""
    raw_lines = [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    if not raw_lines:
        return []

    rows: list[dict[str, str]] = []
    reader = csv.reader(raw_lines)
    for parts in reader:
        if not parts:
            continue
        target = parts[0].strip()
        if target.lower() in ("biz", "biz_or_url", "url") and len(parts) >= 2:
            continue
        name = parts[1].strip() if len(parts) >= 2 and parts[1].strip() else ""
        category = parts[2].strip() if len(parts) >= 3 and parts[2].strip() else default_category
        rows.append({"target": target, "name": name, "category": category})
    return rows


@app.command()
def serve(
    host: str | None = typer.Option(None, help="Bind host (defaults to HOST env / 127.0.0.1)."),
    port: int | None = typer.Option(None, help="Bind port (defaults to PORT env / 8090)."),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Start the read-only RSS/OPML HTTP server and background sync scheduler."""
    _setup_logging(verbose)
    settings = _get_settings()
    if host is not None:
        settings.host = host
    if port is not None:
        settings.port = port
    fastapi_app = create_app(settings)
    uvicorn.run(fastapi_app, host=settings.host, port=settings.port)


@auth_app.command("set")
def auth_set(
    cookie: str | None = typer.Option(None, help="weread.qq.com Cookie header string."),
    cookie_file: Path | None = typer.Option(
        None, exists=True, dir_okay=False, help="Read Cookie string from file (safer than argv)."
    ),
) -> None:
    """Store WeRead Cookie in SQLite and reset auth_status to ok."""
    settings = _get_settings()
    db = Database(settings.db_path)

    if cookie_file is not None:
        raw_cookie = cookie_file.read_text(encoding="utf-8")
    elif cookie is not None:
        raw_cookie = cookie
    elif not sys.stdin.isatty():
        raw_cookie = sys.stdin.read()
    else:
        raw_cookie = typer.prompt("WeRead cookie", hide_input=True)

    final_cookie = sanitize_cookie_header(raw_cookie)
    if not final_cookie:
        typer.echo("Error: cookie must be non-empty.", err=True)
        raise typer.Exit(code=1)

    lowered = final_cookie.lower()
    if "uv run " in lowered or "pbpaste" in lowered:
        typer.echo(
            "Error: clipboard/input looks like a shell command, not a Cookie string.",
            err=True,
        )
        raise typer.Exit(code=1)

    parsed = parse_cookie_string(final_cookie)
    missing = [k for k in ("wr_vid", "wr_skey") if k not in parsed]
    if missing:
        typer.echo(
            f"Warning: Cookie is missing expected WeRead key(s): {', '.join(missing)}.",
            err=True,
        )

    db.set_auth(final_cookie)
    typer.echo(f"Saved WeRead cookie to {settings.db_path} (auth_status=ok).")


@auth_app.command("status")
def auth_status() -> None:
    """Print current WeRead auth status (with credentials redacted)."""
    settings = _get_settings()
    db = Database(settings.db_path)
    auth = db.get_auth()
    parsed = parse_cookie_string(auth["cookie"])
    out = {
        "status": auth["status"],
        "cookie_length": len(auth["cookie"]),
        "has_wr_vid": "wr_vid" in parsed,
        "has_wr_skey": "wr_skey" in parsed,
        "has_wr_rt": "wr_rt" in parsed,
        "updated_at": auth["updated_at"],
        "last_error": auth["last_error"],
    }
    typer.echo(json.dumps(out, ensure_ascii=False, indent=2))


@auth_app.command("refresh")
def auth_refresh(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    """Hit weread.qq.com/web/shelf once to pick up refreshed Set-Cookie headers."""
    _setup_logging(verbose)
    settings = _get_settings()
    db = Database(settings.db_path)
    auth = db.get_auth()
    if auth["status"] == "unconfigured":
        typer.echo(
            "Error: WeRead cookie not configured. Run `wechat-rss auth set` first.",
            err=True,
        )
        raise typer.Exit(code=1)

    try:
        with WeReadClient() as client:
            _, updated_keys = client.refresh_session(
                cookie=auth["cookie"],
                on_cookie_updated=db.update_auth_cookie,
            )
    except RateLimitError as exc:
        db.set_auth_status("rate_limited", str(exc))
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(
        json.dumps(
            {"status": "ok", "refreshed_cookie_keys": updated_keys},
            ensure_ascii=False,
            indent=2,
        )
    )


@app.command("import")
def import_accounts(
    file: Path = typer.Argument(..., exists=True, dir_okay=False, help="Text or CSV file."),
    category: str = typer.Option("WeChat", help="Default OPML/reader category."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview only; do not write to DB."),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Batch import accounts from article URLs (long/short) or direct __biz values."""
    _setup_logging(verbose)
    settings = _get_settings()
    entries = _parse_import_file(file, category)
    if not entries:
        typer.echo("No entries found in file.")
        return

    resolved: list[dict[str, str]] = []
    with httpx.Client(follow_redirects=True, timeout=20.0, trust_env=False) as client:
        for entry in entries:
            target = entry["target"]
            if target.startswith(("http://", "https://")):
                try:
                    info = resolve_account_from_url(target, client)
                    name = entry["name"] or info["name"]
                    resolved.append(
                        {
                            "biz": info["biz"],
                            "slug": info["slug"],
                            "name": name,
                            "category": entry["category"],
                        }
                    )
                    typer.echo(f"[OK] {name} | biz={info['biz']} | cat={entry['category']}")
                except Exception as exc:
                    typer.echo(f"[FAIL] {target}: {exc}", err=True)
            else:
                biz = target
                slug = biz_to_slug(biz)
                name = entry["name"] or biz
                resolved.append(
                    {
                        "biz": biz,
                        "slug": slug,
                        "name": name,
                        "category": entry["category"],
                    }
                )
                typer.echo(f"[OK] {name} | biz={biz} | cat={entry['category']}")

    if dry_run:
        typer.echo(f"\nDry-run complete. {len(resolved)}/{len(entries)} resolved (DB untouched).")
        return

    db = Database(settings.db_path)
    for item in resolved:
        db.upsert_account(
            biz=item["biz"],
            slug=item["slug"],
            name=item["name"],
            category=item["category"],
            enabled=True,
        )
    typer.echo(f"\nImported {len(resolved)} account(s) into {settings.db_path}.")


@app.command("list")
def list_accounts() -> None:
    """List all configured accounts and their RSS feed URLs."""
    settings = _get_settings()
    db = Database(settings.db_path)
    accounts = db.list_accounts()
    if not accounts:
        typer.echo("No accounts configured.")
        return
    base = settings.normalized_feed_base_url
    for acc in accounts:
        state = "ON" if acc["enabled"] else "OFF"
        typer.echo(
            f"[{state}] {acc['name']} | cat={acc['category']} | "
            f"articles={acc['article_count']} | {base}/feed/{acc['slug']}.xml"
        )


@app.command("weread-probe")
def weread_probe(
    slug: str | None = typer.Option(None, help="Account slug to probe."),
    biz: str | None = typer.Option(None, help="Account __biz or MP_WXS_* ID to probe."),
    delay: float = typer.Option(2.0, help="Delay (seconds) between cover and content requests."),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Probe one account on WeRead (/api/mp/cover + /web/mp/content) without leaking cookies."""
    _setup_logging(verbose)
    settings = _get_settings()
    db = Database(settings.db_path)
    auth = db.get_auth()
    if auth["status"] == "unconfigured":
        typer.echo(
            "Error: WeRead cookie not configured. Run `wechat-rss auth set` first.",
            err=True,
        )
        raise typer.Exit(code=1)

    target_biz = biz
    if not target_biz and slug:
        acc = db.get_account_by_slug(slug)
        if acc is None:
            typer.echo(f"Error: account slug not found: {slug}", err=True)
            raise typer.Exit(code=1)
        target_biz = acc["biz"]
    if not target_biz:
        accounts = db.list_accounts(enabled_only=True)
        if not accounts:
            typer.echo(
                "Error: no enabled accounts configured; pass --biz or import first.",
                err=True,
            )
            raise typer.Exit(code=1)
        target_biz = accounts[0]["biz"]

    with WeReadClient() as client:
        report = client.probe_account(
            cookie=auth["cookie"],
            biz=target_biz,
            delay_seconds=max(0.0, delay),
            on_cookie_updated=db.update_auth_cookie,
        )
    typer.echo(json.dumps(report, ensure_ascii=False, indent=2))


@app.command()
def sync(
    slug: str | None = typer.Option(None, help="Sync only a single account slug."),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Run one sync cycle immediately."""
    _setup_logging(verbose)
    settings = _get_settings()
    db = Database(settings.db_path)
    overrides = db.get_runtime_settings()
    if "sync_interval_hours" in overrides:
        settings = settings.model_copy(
            update={"sync_interval_hours": float(overrides["sync_interval_hours"])}
        )
    with WeReadClient() as client:
        summary = sync_all(db, client, settings, only_slug=slug)
    typer.echo(json.dumps(summary, ensure_ascii=False, indent=2))
    if summary["status"] in ("expired", "rate_limited", "unconfigured"):
        raise typer.Exit(code=1)


@app.command()
def reclean() -> None:
    """Re-clean all stored articles from raw_html locally (0 WeChat API calls)."""
    settings = _get_settings()
    db = Database(settings.db_path)
    rows = db.list_articles_for_reclean()
    ok = 0
    failed = 0
    for row in rows:
        try:
            cover_url = extract_cover_url_from_meta(row.get("raw_meta_json") or "")
            cleaned = clean_content_fragment(row["raw_html"], cover_url=cover_url)
            db.update_article_clean_html(row["id"], cleaned)
            ok += 1
        except ArticleFetchError as exc:
            typer.echo(f"[SKIP] article_id={row['id']}: {exc}", err=True)
            failed += 1
    typer.echo(f"Reclean complete: {ok} updated, {failed} skipped.")


@app.command("sync-miniflux")
def sync_miniflux(
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Preview changes without creating feeds."
    ),
) -> None:
    """Register missing RSS feeds into NAS Miniflux via REST API."""
    settings = _get_settings()
    mf_url = settings.normalized_miniflux_url
    mf_token = settings.miniflux_token.strip()
    if not mf_url or not mf_token:
        typer.echo("Error: MINIFLUX_URL and MINIFLUX_TOKEN must be configured.", err=True)
        raise typer.Exit(code=1)

    db = Database(settings.db_path)
    accounts = db.list_accounts(enabled_only=True)
    base = settings.normalized_feed_base_url
    headers = {"X-Auth-Token": mf_token}

    with httpx.Client(
        base_url=mf_url,
        headers=headers,
        timeout=20.0,
        trust_env=False,
    ) as client:
        cats_resp = client.get("/v1/categories")
        cats_resp.raise_for_status()
        categories = {c["title"]: c["id"] for c in cats_resp.json()}

        feeds_resp = client.get("/v1/feeds")
        feeds_resp.raise_for_status()
        existing_urls = {f["feed_url"] for f in feeds_resp.json()}

        created = 0
        for acc in accounts:
            feed_url = f"{base}/feed/{acc['slug']}.xml"
            if feed_url in existing_urls:
                typer.echo(f"[SKIP] already subscribed: {acc['name']} ({feed_url})")
                continue
            cat_name = acc.get("category") or "WeChat"
            cat_id = categories.get(cat_name)
            if cat_id is None:
                typer.echo(
                    f"[WARN] Miniflux category '{cat_name}' not found for {acc['name']}; "
                    "skipping.",
                    err=True,
                )
                continue
            if dry_run:
                typer.echo(f"[PLAN] add {acc['name']} -> {cat_name} (id={cat_id}) {feed_url}")
                created += 1
                continue
            resp = client.post("/v1/feeds", json={"feed_url": feed_url, "category_id": cat_id})
            resp.raise_for_status()
            typer.echo(f"[OK] added {acc['name']} -> {cat_name} ({feed_url})")
            created += 1

    action = "Planned" if dry_run else "Created"
    typer.echo(f"\n{action} {created} Miniflux feed(s).")
