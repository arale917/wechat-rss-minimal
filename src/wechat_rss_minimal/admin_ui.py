# ruff: noqa: E501
from __future__ import annotations

from pathlib import Path

_STYLES_DIR = Path(__file__).resolve().parent / "styles"
_BRAND_CORE_PATH = _STYLES_DIR / "brand-core.css"
_THEME_PRODUCT_PATH = _STYLES_DIR / "theme-product.css"

_FOUNDRY_HEAD_SNIPPET = """  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,400;9..144,500;9..144,600;9..144,700&family=DM+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" />
  <script>
    if ((location.hostname === "localhost" || location.hostname === "127.0.0.1") && window.self !== window.top) {
      var s = document.createElement("script");
      s.src = "http://localhost:3000/foundry-bridge.js";
      document.head.appendChild(s);
    }
  </script>"""


def _load_styles_css() -> str:
    brand_core = _BRAND_CORE_PATH.read_text(encoding="utf-8")
    theme_css = _THEME_PRODUCT_PATH.read_text(encoding="utf-8")
    return f"{brand_core}\n\n{theme_css}"


_CACHED_STYLES_CSS = _load_styles_css()

_ADMIN_UI_TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>wechat-rss-minimal</title>
<!-- __FOUNDRY_HEAD__ -->
  <script>
    (function () {
      try {
        var saved = localStorage.getItem("wechat_rss_theme");
        if (saved === "light" || saved === "dark") {
          document.documentElement.dataset.theme = saved;
          document.documentElement.classList.toggle("dark", saved === "dark");
        } else if (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) {
          document.documentElement.classList.add("dark");
        }
      } catch (_) {}
    })();
  </script>
  <style>
/* __BRAND_DNA_AND_THEME__ */

    /* Variable bridge: existing admin UI tokens -> Brand DNA & product theme */
    :root {
      --bg: var(--brand-bg);
      --card: var(--brand-surface);
      --input-bg: var(--brand-surface);
      --hover-bg: color-mix(in srgb, var(--brand-text) 5%, var(--brand-surface));
      --box-bg: color-mix(in srgb, var(--brand-text) 3%, var(--brand-bg));
      --text: var(--brand-text);
      --muted: var(--brand-text-muted);
      --border: var(--brand-border);
      --border-hover: color-mix(in srgb, var(--brand-text) 28%, var(--brand-border));
      --border-soft: color-mix(in srgb, var(--brand-border) 62%, transparent);
      --dot-idle: color-mix(in srgb, var(--brand-text-muted) 72%, transparent);
      --primary: var(--brand-accent);
      --primary-hover: color-mix(in srgb, var(--brand-accent) 88%, #000000);
      --primary-soft: color-mix(in srgb, var(--brand-accent) 12%, transparent);
      --primary-ring: color-mix(in srgb, var(--brand-accent) 22%, transparent);
      --ok: var(--brand-success);
      --ok-bg: color-mix(in srgb, var(--brand-success) 13%, transparent);
      --ok-border: color-mix(in srgb, var(--brand-success) 38%, transparent);
      --warn: var(--brand-warning);
      --warn-dot: var(--brand-warning);
      --warn-bg: color-mix(in srgb, var(--brand-warning) 13%, transparent);
      --warn-border: color-mix(in srgb, var(--brand-warning) 38%, transparent);
      --err: var(--brand-danger);
      --err-bg: color-mix(in srgb, var(--brand-danger) 12%, transparent);
      --err-border: color-mix(in srgb, var(--brand-danger) 38%, transparent);
      --backdrop: color-mix(in srgb, var(--brand-text) 42%, transparent);
      --shadow: var(--brand-shadow-surface);
      --shadow-lg: 0 16px 40px color-mix(in srgb, var(--brand-text) 16%, transparent);
      --toast-bg: var(--brand-text);
      --toast-text: var(--brand-surface);
      --toast-border: color-mix(in srgb, var(--brand-text) 85%, var(--brand-border));
    }
    @media (prefers-color-scheme: dark) {
      :root:not([data-theme="light"]):not([data-foundry-mode="light"]) {
        --input-bg: var(--brand-bg);
        --primary-hover: color-mix(in srgb, var(--brand-accent) 88%, #ffffff);
        --ok-bg: color-mix(in srgb, var(--brand-success) 15%, transparent);
        --warn-bg: color-mix(in srgb, var(--brand-warning) 16%, transparent);
        --err-bg: color-mix(in srgb, var(--brand-danger) 15%, transparent);
        --backdrop: rgba(1, 4, 9, 0.65);
        --shadow-lg: 0 16px 40px rgba(1, 4, 9, 0.6);
        --toast-bg: color-mix(in srgb, var(--brand-surface) 92%, #ffffff);
        --toast-text: var(--brand-text);
        --toast-border: var(--brand-border);
      }
    }
    html[data-theme="dark"]:not([data-foundry-mode="light"]),
    html.dark {
      --input-bg: var(--brand-bg);
      --primary-hover: color-mix(in srgb, var(--brand-accent) 88%, #ffffff);
      --ok-bg: color-mix(in srgb, var(--brand-success) 15%, transparent);
      --warn-bg: color-mix(in srgb, var(--brand-warning) 16%, transparent);
      --err-bg: color-mix(in srgb, var(--brand-danger) 15%, transparent);
      --backdrop: rgba(1, 4, 9, 0.65);
      --shadow-lg: 0 16px 40px rgba(1, 4, 9, 0.6);
      --toast-bg: color-mix(in srgb, var(--brand-surface) 92%, #ffffff);
      --toast-text: var(--brand-text);
      --toast-border: var(--brand-border);
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 20px 16px 64px;
      font-family: var(--font-body);
      background: var(--bg);
      color: var(--text);
      line-height: var(--brand-leading-body);
      -webkit-font-smoothing: antialiased;
    }
    .wrap { max-width: 820px; margin: 0 auto; }

    /* Top Header */
    .topbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
      margin-bottom: 16px;
    }
    .brand {
      display: flex;
      align-items: baseline;
      gap: 10px;
      flex-wrap: wrap;
    }
    .brand h1 {
      font-family: var(--font-heading);
      font-size: 22px;
      font-weight: var(--brand-heading-weight);
      letter-spacing: var(--brand-heading-tracking);
      margin: 0;
    }
    .brand span {
      font-size: 13px;
      color: var(--muted);
    }
    .topbar-right {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }

    /* Status Pills */
    .pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 5px 10px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--card);
      color: var(--text);
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      transition: background var(--brand-duration) var(--brand-ease), border-color var(--brand-duration) var(--brand-ease);
    }
    .pill:hover { background: var(--hover-bg); border-color: var(--border-hover); }
    .dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: var(--dot-idle);
      flex-shrink: 0;
    }
    .dot.ok { background: var(--ok); }
    .dot.warn { background: var(--warn-dot); }
    .dot.err { background: var(--err); }

    .icon-btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 30px;
      height: 30px;
      padding: 0;
      border-radius: var(--brand-radius-control);
      font-size: 14px;
      line-height: 1;
    }

    /* Cards & Banners */
    .card {
      background: var(--card);
      border: var(--brand-border-width) solid var(--brand-surface-border);
      border-radius: var(--brand-radius-card);
      padding: var(--brand-card-padding);
      margin-bottom: var(--brand-gap);
      box-shadow: var(--brand-shadow-surface);
    }
    .card-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      margin-bottom: 10px;
    }
    .card-head h2 {
      font-family: var(--font-heading);
      font-size: 16px;
      font-weight: var(--brand-heading-weight);
      letter-spacing: var(--brand-heading-tracking);
      margin: 0;
    }
    .banner {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      padding: 10px 14px;
      border-radius: var(--brand-radius-card);
      border: var(--brand-border-width) solid var(--border);
      background: var(--card);
      margin-bottom: var(--brand-gap);
      font-size: 13px;
    }
    .banner.warn { background: var(--warn-bg); border-color: var(--warn-border); }
    .banner.err { background: var(--err-bg); border-color: var(--err-border); }
    .banner-inline {
      display: flex;
      align-items: center;
      gap: 8px;
      flex: 1;
      min-width: 240px;
    }
    .banner-inline input { flex: 1; min-width: 160px; }

    /* Form elements */
    label { display: block; font-size: 13px; font-weight: 600; margin-bottom: 6px; }
    input[type="text"], input[type="password"], input[type="number"], textarea {
      width: 100%;
      padding: 8px 11px;
      border: 1px solid var(--border);
      border-radius: var(--brand-radius-control);
      font-size: 14px;
      background: var(--input-bg);
      color: var(--text);
      font-family: inherit;
      outline: none;
      transition: border-color var(--brand-duration) var(--brand-ease), box-shadow var(--brand-duration) var(--brand-ease);
    }
    input[type="text"]:focus,
    input[type="password"]:focus,
    input[type="number"]:focus,
    textarea:focus {
      border-color: var(--primary);
      box-shadow: 0 0 0 3px var(--primary-ring);
    }
    textarea {
      min-height: 56px;
      resize: vertical;
      font-size: 13px;
      line-height: 1.5;
    }
    #linksInput {
      min-height: 56px;
      max-height: 220px;
      overflow-y: auto;
      resize: none;
    }

    button {
      padding: 7px 13px;
      border: 1px solid var(--border);
      border-radius: var(--brand-radius-control);
      background: var(--card);
      color: var(--text);
      font-family: inherit;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
      transition: background var(--brand-duration) var(--brand-ease), border-color var(--brand-duration) var(--brand-ease), color var(--brand-duration) var(--brand-ease);
    }
    button:hover { background: var(--hover-bg); border-color: var(--border-hover); }
    button.primary {
      background: var(--primary);
      border-color: var(--primary);
      color: var(--brand-accent-fg);
    }
    button.primary:hover { background: var(--primary-hover); border-color: var(--primary-hover); }
    button.danger {
      color: var(--err);
      border-color: var(--err-border);
      background: var(--err-bg);
    }
    button.danger:hover { border-color: var(--err); }
    button.ghost {
      border-color: transparent;
      background: transparent;
      color: var(--muted);
      padding: 4px 7px;
      font-weight: 500;
    }
    button.ghost:hover { background: var(--hover-bg); color: var(--text); border-color: transparent; }
    button.ghost.danger-text:hover { color: var(--err); background: var(--err-bg); }
    button.sm { padding: 4px 9px; font-size: 12px; border-radius: var(--brand-radius-control); }
    button:disabled { opacity: 0.55; cursor: not-allowed; }

    .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
    .actions {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      margin-top: 10px;
      flex-wrap: wrap;
    }
    .muted { color: var(--muted); font-size: 12px; }
    .mono {
      font-family: var(--font-mono);
      font-size: 12px;
      word-break: break-all;
    }
    .hidden { display: none !important; }

    /* Feedback Boxes */
    .box {
      margin-top: 12px;
      padding: 11px 14px;
      border-radius: var(--brand-radius-card);
      border: var(--brand-border-width) solid var(--border);
      background: var(--box-bg);
      font-size: 13px;
    }
    .box.ok { background: var(--ok-bg); border-color: var(--ok-border); }
    .box.warn { background: var(--warn-bg); border-color: var(--warn-border); }
    .box.err { background: var(--err-bg); border-color: var(--err-border); }

    .feed-bar {
      display: flex;
      gap: 8px;
      align-items: center;
      margin-top: 10px;
      background: var(--input-bg);
      border: 1px solid var(--border);
      border-radius: var(--brand-radius-control);
      padding: 7px 10px;
      flex-wrap: wrap;
    }
    .feed-bar code { flex: 1; min-width: 180px; }

    .badge {
      display: inline-block;
      padding: 1px 7px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
      border: 1px solid var(--border);
      background: var(--card);
      color: var(--text);
      vertical-align: middle;
    }
    .badge.ok { background: var(--ok-bg); border-color: var(--ok-border); color: var(--ok); }
    .badge.warn { background: var(--warn-bg); border-color: var(--warn-border); color: var(--warn); }
    .badge.err { background: var(--err-bg); border-color: var(--err-border); color: var(--err); }

    /* Tables */
    .table-wrap { width: 100%; overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 4px; }
    th, td {
      text-align: left;
      padding: 9px 8px;
      border-bottom: 1px solid var(--border-soft);
      vertical-align: middle;
    }
    th { color: var(--muted); font-weight: 600; font-size: 12px; }
    th:first-child, td:first-child { padding-left: 0; }
    th:last-child, td:last-child { padding-right: 0; }
    tr:last-child td { border-bottom: none; }
    .acc-name-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; min-height: 24px; }
    .acc-name-btn {
      border: none;
      background: transparent;
      padding: 2px 5px;
      margin-left: -5px;
      border-radius: var(--brand-radius-control);
      font-weight: 700;
      font-size: 13px;
      color: var(--text);
      display: inline-flex;
      align-items: center;
      gap: 5px;
      cursor: pointer;
    }
    .acc-name-btn:hover, .acc-name-btn:focus-visible {
      background: var(--hover-bg);
      border-color: transparent;
    }
    .acc-name-btn .edit-hint {
      opacity: 0;
      font-size: 12px;
      font-weight: 500;
      color: var(--muted);
      transition: opacity 0.15s;
    }
    .acc-name-btn:hover .edit-hint, .acc-name-btn:focus-visible .edit-hint {
      opacity: 1;
    }
    .acc-meta {
      margin-top: 2px;
      color: var(--muted);
      font-size: 12px;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      max-width: 460px;
    }
    .inline-rename-wrap {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-wrap: wrap;
    }
    .inline-rename-input {
      width: 170px !important;
      padding: 3px 8px !important;
      font-size: 13px !important;
    }
    .col-freq { width: 112px; text-align: center; font-variant-numeric: tabular-nums; }
    .col-count { width: 72px; text-align: center; font-variant-numeric: tabular-nums; }
    .col-act { width: 204px; text-align: right; white-space: nowrap; }
    .row-actions {
      display: inline-flex;
      align-items: center;
      justify-content: flex-end;
      gap: 4px;
    }
    .row-actions > .ghost:last-child { padding-right: 2px; margin-right: -2px; }
    .freq-select {
      font-family: inherit;
      font-size: 12px;
      padding: 4px 6px;
      border: 1px solid var(--border);
      border-radius: var(--brand-radius-control);
      background: var(--input-bg);
      color: var(--text);
      cursor: pointer;
    }
    .freq-select.custom {
      border-color: var(--primary);
      background: var(--primary-soft);
      color: var(--primary);
      font-weight: 500;
    }

    .toolbar {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }
    .toolbar input[type="text"] {
      width: 185px;
      padding: 6px 10px;
      font-size: 13px;
    }

    /* Scheduler Status Strip */
    .status-strip {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      padding: 4px 8px 0;
      font-size: 12px;
      font-variant-numeric: tabular-nums;
      color: var(--muted);
      text-align: center;
      flex-wrap: wrap;
    }

    /* Modals */
    .modal-backdrop {
      position: fixed;
      inset: 0;
      background: var(--backdrop);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 16px;
      z-index: 1000;
    }
    .modal {
      width: 100%;
      max-width: 480px;
      max-height: 90vh;
      overflow-y: auto;
      background: var(--card);
      border: var(--brand-border-width) solid var(--brand-surface-border);
      border-radius: calc(var(--brand-radius-card) + 4px);
      box-shadow: var(--shadow-lg);
      padding: 18px 20px 20px;
    }
    .modal-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 14px;
    }
    .modal-head h2 {
      margin: 0;
      font-family: var(--font-heading);
      font-size: 17px;
      font-weight: var(--brand-heading-weight);
      letter-spacing: var(--brand-heading-tracking);
    }
    .form-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
      margin-bottom: 12px;
    }
    @media (max-width: 520px) {
      .form-grid { grid-template-columns: 1fr; }
      .col-act { width: auto; }
      .acc-meta { max-width: 220px; }
    }
    .field-help {
      color: var(--muted);
      font-size: 12px;
      margin-top: 4px;
      line-height: 1.4;
    }

    /* Toast */
    .toast-container {
      position: fixed;
      right: 18px;
      bottom: 18px;
      display: flex;
      flex-direction: column;
      gap: 8px;
      z-index: 1200;
      pointer-events: none;
    }
    .toast {
      pointer-events: auto;
      padding: 9px 14px;
      border-radius: var(--brand-radius-control);
      font-size: 13px;
      font-weight: 500;
      background: var(--toast-bg);
      color: var(--toast-text);
      border: 1px solid var(--toast-border);
      box-shadow: var(--shadow-lg);
      opacity: 0;
      transform: translateY(8px);
      transition: opacity 0.18s ease, transform 0.18s ease;
    }
    .toast.show { opacity: 1; transform: translateY(0); }
    .toast.ok { border-color: var(--ok-border); }
    .toast.err { border-color: var(--err-border); color: var(--err); background: var(--card); }
  </style>
</head>
<body>
<div class="wrap">
  <!-- Header -->
  <header class="topbar">
    <div class="brand">
      <h1>wechat-rss-minimal</h1>
      <span>微信公众号 → 全文 RSS</span>
    </div>
    <div class="topbar-right">
      <button id="tokenPill" class="pill" type="button" title="点击管理连接凭据（ADMIN_TOKEN）">
        <span id="tokenDot" class="dot"></span>
        <span id="tokenPillText">未连接</span>
      </button>
      <button id="cookiePill" class="pill" type="button" title="点击更新或续期微信读书 Cookie">
        <span id="cookieDot" class="dot"></span>
        <span id="cookiePillText">Cookie 未知</span>
      </button>
      <button id="openSettingsBtn" class="sm" type="button" title="抓取频率、静默时段与 RSS 标题前缀">设置</button>
      <button id="themeToggleBtn" class="icon-btn" type="button" aria-label="切换深浅主题" title="切换深浅主题">🌙</button>
    </div>
  </header>

  <!-- Inline Connect Banner (auto-hides once connected) -->
  <div id="connectBanner" class="banner">
    <div class="banner-inline">
      <input id="quickTokenInput" type="password" autocomplete="off" placeholder="输入 .env 中的 ADMIN_TOKEN 连接服务（保存在当前浏览器）" />
      <button id="quickConnectBtn" class="primary" type="button">连接</button>
    </div>
    <div id="quickTokenMsg" class="muted hidden" style="width:100%;"></div>
  </div>

  <!-- Cookie Warning Banner (only shown when connected and Cookie needs attention) -->
  <div id="cookieBanner" class="banner warn hidden">
    <span id="cookieBannerText">尚未配置微信读书 Cookie，可先生成 RSS，配置后即可自动抓文。</span>
    <button id="cookieBannerBtn" class="sm" type="button">去配置 Cookie</button>
  </div>

  <!-- Primary Hero: Unified Single & Batch RSS Generator -->
  <section class="card">
    <div class="card-head">
      <h2>获取 RSS 链接</h2>
      <span class="muted">单条或批量（换行 / 空格分隔，单次最多 50 个）</span>
    </div>
    <textarea
      id="linksInput"
      class="mono"
      rows="2"
      placeholder="粘贴 1 个或多个微信文章链接 / __biz（支持换行或空格分隔）"
    ></textarea>
    <div class="actions">
      <div class="row">
        <button id="generateBtn" class="primary" type="button">生成 RSS 链接</button>
        <button id="clearInputBtn" class="ghost sm hidden" type="button">清空</button>
      </div>
      <span class="muted">已存在的公众号会直接返回现有 RSS，不会重复导入</span>
    </div>
    <div id="genResult" class="hidden"></div>
  </section>

  <!-- Subscriptions List -->
  <section class="card">
    <div class="card-head">
      <h2>已订阅公众号（<span id="accCount">0</span>）</h2>
      <div class="toolbar">
        <input id="filterInput" type="text" placeholder="搜索公众号或 __biz..." />
        <button id="refreshBtn" class="sm" type="button">刷新</button>
        <a href="/opml.xml" download="wechat-rss.opml" style="text-decoration:none;">
          <button class="sm" type="button">导出全部 OPML</button>
        </a>
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>公众号</th>
            <th class="col-freq">抓取频率</th>
            <th class="col-count">已抓文章</th>
            <th class="col-act">操作</th>
          </tr>
        </thead>
        <tbody id="accTableBody">
          <tr><td colspan="4" class="muted">请先连接 ADMIN_TOKEN</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <!-- Minimal Scheduler Status Strip -->
  <div id="schedulerStatusStrip" class="status-strip hidden"></div>
</div>

<!-- Token Modal -->
<div id="tokenModal" class="modal-backdrop hidden" role="dialog" aria-modal="true" aria-labelledby="tokenModalTitle">
  <div class="modal">
    <div class="modal-head">
      <h2 id="tokenModalTitle">管理凭据（ADMIN_TOKEN）</h2>
      <button class="ghost" type="button" data-close-modal aria-label="关闭">✕</button>
    </div>
    <div class="row">
      <input id="modalTokenInput" type="password" autocomplete="off" style="flex:1; min-width:180px;" placeholder="输入 .env 中配置的 ADMIN_TOKEN" />
      <button id="modalConnectBtn" class="primary" type="button">连接</button>
      <button id="disconnectBtn" class="sm" type="button">断开</button>
    </div>
    <div id="modalTokenMsg" class="field-help" style="margin-top:8px;">保存在当前浏览器的 localStorage 中，下次打开自动连接。</div>
  </div>
</div>

<!-- Cookie Modal -->
<div id="cookieModal" class="modal-backdrop hidden" role="dialog" aria-modal="true" aria-labelledby="cookieModalTitle">
  <div class="modal">
    <div class="modal-head">
      <h2 id="cookieModalTitle">微信读书 Cookie</h2>
      <button class="ghost" type="button" data-close-modal aria-label="关闭">✕</button>
    </div>
    <div class="row" style="justify-content:space-between; margin-bottom:8px;">
      <span id="authBadge" class="badge">未连接</span>
      <button id="authRefreshBtn" class="sm" type="button">触发续期</button>
    </div>
    <div id="authMeta" class="muted" style="margin-bottom:12px;">连接后显示当前 Cookie 状态（不会展示 Cookie 原文）。</div>
    <label for="cookieInput">粘贴完整 Cookie 请求头（weread.qq.com）</label>
    <textarea id="cookieInput" class="mono" style="min-height:78px;" placeholder="wr_vid=...; wr_skey=...; wr_rt=..."></textarea>
    <div class="row" style="margin-top:10px;">
      <button id="saveCookieBtn" class="primary" type="button">保存 Cookie</button>
    </div>
    <div id="cookieMsg" class="hidden"></div>
  </div>
</div>

<!-- Settings Modal (Runtime Settings Only) -->
<div id="settingsModal" class="modal-backdrop hidden" role="dialog" aria-modal="true" aria-labelledby="settingsTitle">
  <div class="modal">
    <div class="modal-head">
      <h2 id="settingsTitle">抓取与输出设置</h2>
      <button class="ghost" type="button" data-close-modal aria-label="关闭">✕</button>
    </div>
    <div class="form-grid">
      <div>
        <label for="settingIntervalInput">默认抓取间隔（小时）</label>
        <input id="settingIntervalInput" type="number" min="0.5" max="168" step="0.5" placeholder="6" />
        <div class="field-help">设为“默认”的公众号每隔 N 小时抓一次（0.5–168）。</div>
      </div>
      <div>
        <label for="settingQuietInput">静默时段</label>
        <input id="settingQuietInput" type="text" class="mono" placeholder="00:30-07:30" />
        <div class="field-help">北京时间暂停抓取时段；留空则全天抓取。</div>
      </div>
    </div>
    <div style="margin-bottom:14px;">
      <label for="settingPrefixInput">RSS 标题前缀</label>
      <input id="settingPrefixInput" type="text" placeholder="公众号-" />
      <div class="field-help">显示在阅读器中的频道名前缀，留空则直接显示公众号原名。</div>
    </div>
    <div class="row">
      <button id="saveSettingsBtn" class="primary" type="button">保存设置</button>
    </div>
    <div id="settingsMsg" class="hidden"></div>
  </div>
</div>

<!-- Toast Container -->
<div id="toastContainer" class="toast-container" aria-live="polite"></div>

<script>
const STORAGE_KEY = "wechat_rss_admin_token";
const THEME_KEY = "wechat_rss_theme";
const ANONYMOUS_ADMIN = __ANONYMOUS_ADMIN__;

let isConnected = false;
let authStatus = "unknown";
let authUpdatedAt = null;
let allAccounts = [];
let lastBatchOpml = "";
let defaultSyncIntervalHours = 6;
let schedulerMeta = null;
let bgSyncTimer = null;
let bgSyncTicks = 0;
let editingSlug = null;
let confirmDeleteSlug = null;

const $ = (id) => document.getElementById(id);

function getToken() {
  return localStorage.getItem(STORAGE_KEY) || $("modalTokenInput").value.trim() || $("quickTokenInput").value.trim() || "";
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatTs(ts) {
  if (!ts) return "-";
  try { return new Date(ts * 1000).toLocaleString(); } catch (_) { return String(ts); }
}

function formatRelativeAgo(ts) {
  if (!ts) return "";
  const diff = Math.max(0, Math.floor(Date.now() / 1000 - ts));
  if (diff < 60) return "刚刚";
  if (diff < 3600) return `${Math.floor(diff / 60)} 分钟前`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} 小时前`;
  return `${Math.floor(diff / 86400)} 天前`;
}

function formatRelativeSync(ts) {
  if (!ts) return "尚未同步";
  const ago = formatRelativeAgo(ts);
  return ago === "刚刚" ? "刚刚同步" : `${ago}同步`;
}

function formatLag(seconds) {
  const s = Math.max(0, Math.floor(Number(seconds) || 0));
  if (s < 60) return `${s}秒`;
  const mins = Math.floor(s / 60);
  if (mins < 60) return `${mins}分钟`;
  const hours = Math.floor(mins / 60);
  const remMins = mins % 60;
  if (hours < 24) return `${hours}小时${remMins ? `${remMins}分` : ""}`;
  const days = Math.floor(hours / 24);
  const remHours = hours % 24;
  return `${days}天${remHours ? `${remHours}小时` : ""}`;
}

function formatIntervalNum(val) {
  const n = Number(val);
  return Number.isFinite(n) ? String(n) : "6";
}

function showToast(message, variant = "info") {
  const container = $("toastContainer");
  const el = document.createElement("div");
  el.className = "toast" + (variant === "ok" ? " ok" : (variant === "err" ? " err" : ""));
  el.textContent = message;
  container.appendChild(el);
  requestAnimationFrame(() => el.classList.add("show"));
  setTimeout(() => {
    el.classList.remove("show");
    setTimeout(() => el.remove(), 220);
  }, variant === "err" ? 3200 : 2200);
}

// Theme toggle (follows system by default; explicit choice persisted in localStorage)
function getEffectiveTheme() {
  const explicit = document.documentElement.dataset.theme;
  if (explicit === "dark" || explicit === "light") return explicit;
  return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function updateThemeButton() {
  const btn = $("themeToggleBtn");
  const eff = getEffectiveTheme();
  const explicit = document.documentElement.dataset.theme;
  btn.textContent = eff === "dark" ? "☀" : "🌙";
  const modeNote = explicit ? (explicit === "dark" ? "当前深色" : "当前浅色") : "跟随系统";
  btn.title = `${modeNote}，点击切换到${eff === "dark" ? "浅色" : "深色"}模式`;
}

$("themeToggleBtn").addEventListener("click", () => {
  const next = getEffectiveTheme() === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  document.documentElement.classList.toggle("dark", next === "dark");
  try { localStorage.setItem(THEME_KEY, next); } catch (_) {}
  updateThemeButton();
});

if (window.matchMedia) {
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
    if (!document.documentElement.dataset.theme && !document.documentElement.dataset.foundryMode) {
      document.documentElement.classList.toggle("dark", getEffectiveTheme() === "dark");
      updateThemeButton();
    }
  });
}
updateThemeButton();

// Auto-expand hero textarea (default 2 lines)
function autoResizeLinksInput() {
  const el = $("linksInput");
  el.style.height = "auto";
  el.style.height = Math.min(Math.max(el.scrollHeight, 56), 220) + "px";
}

async function apiFetch(path, options = {}) {
  const token = getToken();
  const baseHeaders = { "Content-Type": "application/json" };
  if (token) baseHeaders["X-Admin-Token"] = token;
  const headers = Object.assign(baseHeaders, options.headers || {});
  const resp = await fetch(path, Object.assign({}, options, { headers }));
  let data = null;
  try { data = await resp.json(); } catch (_) {}
  if (!resp.ok) {
    const detail = (data && data.detail) ? data.detail : `HTTP ${resp.status}`;
    throw new Error(detail);
  }
  return data;
}

async function copyText(text, btn) {
  let copied = false;
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text);
      copied = true;
    } catch (_) {}
  }
  if (!copied) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.top = "-9999px";
    ta.style.left = "-9999px";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    ta.setSelectionRange(0, text.length);
    try {
      copied = document.execCommand("copy");
    } catch (_) {
      copied = false;
    }
    ta.remove();
  }
  if (btn) {
    const old = btn.textContent;
    btn.textContent = copied ? "已复制" : "复制失败";
    setTimeout(() => { btn.textContent = old; }, 1200);
  }
  showToast(copied ? "已复制 RSS 链接" : "复制失败，请手动选中复制", copied ? "ok" : "err");
}

function downloadXml(xml, filename) {
  if (!xml) return;
  const blob = new Blob([xml], { type: "application/xml;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

// Modals
function closeAllModals() {
  ["tokenModal", "cookieModal", "settingsModal"].forEach((id) => {
    $(id).classList.add("hidden");
  });
}

function openModal(which) {
  closeAllModals();
  if (which === "token") {
    $("modalTokenInput").value = getToken();
    $("tokenModal").classList.remove("hidden");
    $("modalTokenInput").focus();
  } else if (which === "cookie") {
    $("cookieModal").classList.remove("hidden");
    $("cookieInput").focus();
  } else if (which === "settings") {
    $("settingsModal").classList.remove("hidden");
    $("settingIntervalInput").focus();
  }
}

function renderSchedulerStatus() {
  const strip = $("schedulerStatusStrip");
  if (!isConnected || !schedulerMeta) {
    strip.classList.add("hidden");
    return;
  }
  const intervalLabel = formatIntervalNum(schedulerMeta.sync_interval_hours);
  const quiet = schedulerMeta.quiet_hours || "";
  const parts = [];
  if (!schedulerMeta.scheduler_enabled) {
    parts.push("后台自动调度已关闭（仅支持手动触发）");
  } else if (schedulerMeta.in_quiet_hours) {
    parts.push(`当前静默中（${quiet}），时段结束后自动恢复`);
    parts.push(`默认每 ${intervalLabel}h`);
  } else {
    parts.push("调度运行中");
    parts.push(`默认每 ${intervalLabel}h`);
    parts.push(quiet ? `静默 ${quiet}` : "全天抓取（无静默时段）");
  }
  if (schedulerMeta.last_sync_at) {
    parts.push(`最近同步 ${formatRelativeAgo(schedulerMeta.last_sync_at)}`);
  }
  if ((schedulerMeta.bg_sync_pending ?? 0) > 0) {
    parts.push(`后台抓取队列进行中（约 ${schedulerMeta.bg_sync_pending} 个）`);
  }
  const dotCls = !schedulerMeta.scheduler_enabled
    ? "dot"
    : (schedulerMeta.in_quiet_hours ? "dot warn" : "dot ok");
  strip.innerHTML = `<span class="${dotCls}"></span><span>${escapeHtml(parts.join(" · "))}</span>`;
  strip.classList.remove("hidden");
}

function stopBgSyncPolling() {
  if (bgSyncTimer !== null) {
    clearInterval(bgSyncTimer);
    bgSyncTimer = null;
  }
  bgSyncTicks = 0;
}

function startBgSyncPolling() {
  if (bgSyncTimer !== null) return;
  bgSyncTicks = 0;
  bgSyncTimer = setInterval(async () => {
    bgSyncTicks += 1;
    if (!isConnected || bgSyncTicks > 120) {
      stopBgSyncPolling();
      return;
    }
    if (editingSlug || confirmDeleteSlug) {
      await loadRuntimeSettings();
    } else {
      await connectAndLoad();
    }
    if ((schedulerMeta?.bg_sync_pending ?? 0) <= 0) {
      stopBgSyncPolling();
    }
  }, 8000);
}

function updateHeaderState() {
  const tokenPill = $("tokenPill");
  const tokenDot = $("tokenDot");
  const tokenText = $("tokenPillText");
  if (isConnected) {
    tokenDot.className = "dot ok";
    tokenText.textContent = ANONYMOUS_ADMIN ? "已连接（免密）" : "已连接";
    tokenPill.title = ANONYMOUS_ADMIN
      ? "当前为局域网免密模式，点击查看或管理凭据"
      : "已连接服务，点击管理 ADMIN_TOKEN 或断开";
    $("connectBanner").classList.add("hidden");
  } else {
    tokenDot.className = "dot warn";
    tokenText.textContent = "未连接";
    tokenPill.title = "点击输入 ADMIN_TOKEN 连接服务";
    $("connectBanner").classList.remove("hidden");
  }

  const cookiePill = $("cookiePill");
  const cookieDot = $("cookieDot");
  const cookieText = $("cookiePillText");
  const banner = $("cookieBanner");
  const bannerText = $("cookieBannerText");

  if (!isConnected) {
    cookieDot.className = "dot";
    cookieText.textContent = "Cookie 未知";
    cookiePill.title = "连接服务后查看并管理微信读书 Cookie";
    banner.classList.add("hidden");
    renderSchedulerStatus();
    return;
  }

  const updatedNote = authUpdatedAt ? `（更新于 ${formatTs(authUpdatedAt)}）` : "";
  if (authStatus === "ok") {
    cookieDot.className = "dot ok";
    cookieText.textContent = "Cookie 正常";
    cookiePill.title = `点击更新或续期微信读书 Cookie${updatedNote}`;
    banner.classList.add("hidden");
  } else if (authStatus === "unconfigured") {
    cookieDot.className = "dot warn";
    cookieText.textContent = "未配置 Cookie";
    cookiePill.title = "尚未配置微信读书 Cookie，点击立即配置";
    banner.className = "banner warn";
    bannerText.textContent = "微信读书 Cookie 尚未配置，文章将暂停抓取（仍可先生成 RSS 链接）。";
  } else {
    cookieDot.className = "dot err";
    cookieText.textContent = authStatus === "rate_limited" ? "Cookie 限流" : "Cookie 已过期";
    cookiePill.title = `Cookie 需要处理，点击更新${updatedNote}`;
    banner.className = "banner err";
    bannerText.textContent = authStatus === "rate_limited"
      ? "微信读书触发限流，已暂停抓取，请稍后再试或检查 Cookie。"
      : "微信读书 Cookie 已过期，文章已暂停抓取，请更新 Cookie 恢复。";
  }
  renderSchedulerStatus();
}

async function loadRuntimeSettings() {
  try {
    const d = await apiFetch("/admin/settings", { method: "GET" });
    schedulerMeta = d;
    defaultSyncIntervalHours = d.sync_interval_hours ?? 6;
    $("settingIntervalInput").value = defaultSyncIntervalHours;
    $("settingQuietInput").value = d.quiet_hours ?? "";
    $("settingPrefixInput").value = d.feed_title_prefix ?? "";
    renderSchedulerStatus();
    if (!editingSlug && !confirmDeleteSlug) {
      renderAccountsTable();
    }
    if ((d.bg_sync_pending ?? 0) > 0) {
      startBgSyncPolling();
    }
  } catch (_) {}
}

async function loadAuthStatus() {
  try {
    const d = await apiFetch("/admin/auth/status", { method: "GET" });
    authStatus = d.status || "unknown";
    authUpdatedAt = d.updated_at || null;
    const badge = $("authBadge");
    badge.textContent = d.status;
    badge.className = "badge " + (d.status === "ok" ? "ok" : (d.status === "unconfigured" ? "warn" : "err"));
    const flags = [
      `wr_vid: ${d.has_wr_vid ? "✓" : "✗"}`,
      `wr_skey: ${d.has_wr_skey ? "✓" : "✗"}`,
      `wr_rt: ${d.has_wr_rt ? "✓" : "✗"}`,
      `长度: ${d.cookie_length}`,
      `更新于: ${formatTs(d.updated_at)}`,
    ].join(" · ");
    $("authMeta").textContent = d.last_error ? `${flags} · 最近错误: ${d.last_error}` : flags;
  } catch (err) {
    authStatus = "unknown";
    authUpdatedAt = null;
    $("authBadge").textContent = "未授权";
    $("authBadge").className = "badge err";
    $("authMeta").textContent = `无法读取登录态：${err.message}`;
  }
  updateHeaderState();
}

function renderFreqSelect(account) {
  const defaultLabel = `默认 (${formatIntervalNum(defaultSyncIntervalHours)}h)`;
  const presets = [
    ["", defaultLabel],
    ["1", "每 1h"],
    ["2", "每 2h"],
    ["3", "每 3h"],
    ["4", "每 4h"],
    ["12", "每 12h"],
    ["24", "每 24h"],
  ];
  const raw = account.sync_interval_hours;
  const curVal = (raw === null || raw === undefined) ? "" : String(Number(raw));
  const options = presets.slice();
  if (curVal && !options.some(([v]) => v === curVal)) {
    options.push([curVal, `每 ${curVal}h`]);
  }
  const cls = curVal ? "freq-select custom" : "freq-select";
  const optsHtml = options
    .map(([v, label]) => `<option value="${escapeHtml(v)}"${v === curVal ? " selected" : ""}>${escapeHtml(label)}</option>`)
    .join("");
  return `<select class="${cls}" data-freq-slug="${escapeHtml(account.slug)}" data-prev-val="${escapeHtml(curVal)}" aria-label="抓取频率">${optsHtml}</select>`;
}

function renderAccountsTable() {
  const q = $("filterInput").value.trim().toLowerCase();
  const filtered = allAccounts.filter((a) =>
    !q || a.name.toLowerCase().includes(q) || a.biz.toLowerCase().includes(q)
  );
  $("accCount").textContent = String(allAccounts.length);
  const tbody = $("accTableBody");
  if (!isConnected) {
    tbody.innerHTML = '<tr><td colspan="4" class="muted">请先连接 ADMIN_TOKEN</td></tr>';
    return;
  }
  if (!filtered.length) {
    tbody.innerHTML = `<tr><td colspan="4" class="muted">${allAccounts.length ? "没有匹配的公众号" : "还没有订阅任何公众号，请在上方粘贴链接生成"}</td></tr>`;
    return;
  }
  tbody.innerHTML = filtered.map((a) => {
    const isEditing = editingSlug === a.slug;
    const isConfirmingDel = confirmDeleteSlug === a.slug;
    const errBadge = a.last_error
      ? `<span class="badge err" title="${escapeHtml(a.last_error)}">同步异常</span>`
      : "";
    const nameHtml = isEditing
      ? `
        <div class="inline-rename-wrap">
          <input type="text" class="inline-rename-input" data-rename-input="${escapeHtml(a.slug)}" value="${escapeHtml(a.name)}" maxlength="80" />
          <button type="button" class="primary sm" data-rename-save="${escapeHtml(a.slug)}">保存</button>
          <button type="button" class="ghost sm" data-rename-cancel>取消</button>
        </div>
      `
      : `
        <div class="acc-name-row">
          <button type="button" class="acc-name-btn" data-rename-slug="${escapeHtml(a.slug)}" title="点击修改公众号名称"><span>${escapeHtml(a.name)}</span><span class="edit-hint" aria-hidden="true">✎</span></button>
          ${errBadge}
        </div>
      `;
    const syncText = formatRelativeSync(a.last_synced_at);
    const syncTitle = a.last_synced_at ? `最近同步：${formatTs(a.last_synced_at)}` : "尚未执行过同步";
    const lagHtml = (a.latest_lag_seconds !== null && a.latest_lag_seconds !== undefined)
      ? ` · <span title="${escapeHtml(`最近文章发布于 ${formatTs(a.latest_published_at)}，抓取于 ${formatTs(a.latest_fetched_at)}`)}">最新一篇在发文后 ${escapeHtml(formatLag(a.latest_lag_seconds))}抓到</span>`
      : "";
    const metaHtml = `
      <div class="acc-meta">
        <span title="${escapeHtml(syncTitle)}">${escapeHtml(syncText)}</span>${lagHtml}
      </div>
    `;
    const delHtml = isConfirmingDel
      ? `
        <button type="button" class="danger sm" data-delete-confirm="${escapeHtml(a.slug)}" data-delete-name="${escapeHtml(a.name)}">确认删除</button>
        <button type="button" class="ghost sm" data-delete-cancel>取消</button>
      `
      : `<button type="button" class="ghost danger-text sm" data-delete-slug="${escapeHtml(a.slug)}">删除</button>`;
    return `
      <tr>
        <td>${nameHtml}${metaHtml}</td>
        <td class="col-freq">${renderFreqSelect(a)}</td>
        <td class="col-count">${a.article_count ?? 0}</td>
        <td class="col-act">
          <div class="row-actions">
            <button type="button" class="sm" data-copy="${escapeHtml(a.feed_url)}" title="${escapeHtml(`复制 RSS 链接（${a.biz}）`)}">复制 RSS</button>
            <button type="button" class="sm" data-row-sync-slug="${escapeHtml(a.slug)}" title="立即抓取该公众号最新文章">抓一次</button>
            ${delHtml}
          </div>
        </td>
      </tr>
    `;
  }).join("");

  if (editingSlug) {
    const inp = tbody.querySelector(`[data-rename-input="${CSS.escape(editingSlug)}"]`);
    if (inp) {
      inp.focus();
      inp.select();
    }
  }
}

async function submitInlineRename(slug) {
  const inp = document.querySelector(`[data-rename-input="${CSS.escape(slug)}"]`);
  if (!inp) return;
  const nextName = inp.value.trim();
  const current = allAccounts.find((a) => a.slug === slug);
  if (!nextName) {
    showToast("公众号名称不能为空", "err");
    inp.focus();
    return;
  }
  if (current && nextName === current.name) {
    editingSlug = null;
    renderAccountsTable();
    return;
  }
  inp.disabled = true;
  try {
    const res = await apiFetch(`/admin/accounts/${encodeURIComponent(slug)}`, {
      method: "PATCH",
      body: JSON.stringify({ name: nextName }),
    });
    allAccounts = allAccounts.map((a) => (a.slug === slug ? res.account : a));
    editingSlug = null;
    renderAccountsTable();
    showToast(`已改名为「${nextName}」`, "ok");
  } catch (err) {
    inp.disabled = false;
    showToast(`改名失败：${err.message}`, "err");
  }
}

async function connectAndLoad(rawToken) {
  const token = (rawToken ?? getToken()).trim();
  if (!token && !ANONYMOUS_ADMIN) {
    isConnected = false;
    updateHeaderState();
    renderAccountsTable();
    return false;
  }
  if (token) {
    localStorage.setItem(STORAGE_KEY, token);
    $("modalTokenInput").value = token;
    $("quickTokenInput").value = token;
  }

  try {
    const data = await apiFetch("/admin/accounts", { method: "GET" });
    isConnected = true;
    allAccounts = data.accounts || [];
    $("quickTokenMsg").classList.add("hidden");
    $("modalTokenMsg").textContent = ANONYMOUS_ADMIN
      ? `已连接（局域网免密模式），当前共 ${allAccounts.length} 个公众号。`
      : `已连接，当前共 ${allAccounts.length} 个公众号。`;
    $("modalTokenMsg").style.color = "var(--ok)";
    renderAccountsTable();
    await Promise.all([loadAuthStatus(), loadRuntimeSettings()]);
    return true;
  } catch (err) {
    isConnected = false;
    schedulerMeta = null;
    localStorage.removeItem(STORAGE_KEY);
    const errText = `连接失败：${err.message}`;
    $("quickTokenMsg").textContent = errText;
    $("quickTokenMsg").style.color = "var(--err)";
    $("quickTokenMsg").classList.remove("hidden");
    $("modalTokenMsg").textContent = errText;
    $("modalTokenMsg").style.color = "var(--err)";
    updateHeaderState();
    renderAccountsTable();
    return false;
  }
}

function renderGenerateResult(data) {
  const box = $("genResult");
  const results = data.results || [];
  lastBatchOpml = data.batch_opml_xml || "";

  const validItems = results.filter((r) => r.status === "created" || r.status === "existed");
  if (results.length === 1 && validItems.length === 1) {
    const item = validItems[0];
    const a = item.account;
    const isNew = item.status === "created";
    const badge = isNew
      ? '<span class="badge ok">新增</span>'
      : '<span class="badge warn">已存在</span>';

    box.className = "box ok";
    box.innerHTML = `
      <div class="row" style="justify-content:space-between;">
        <div class="row">
          <strong id="singleResultName">${escapeHtml(a.name)}</strong>
          ${badge}
          <span id="singleResultCount" class="muted">已抓 ${a.article_count ?? 0} 篇</span>
        </div>
      </div>
      <div class="feed-bar">
        <code class="mono">${escapeHtml(a.feed_url)}</code>
        <button type="button" class="primary sm" data-copy="${escapeHtml(a.feed_url)}">复制 RSS 链接</button>
      </div>
      <div id="singleSyncNote" class="muted hidden" style="margin-top:8px;"></div>
    `;
    return;
  }

  if (results.length === 1 && results[0].status === "error") {
    box.className = "box err";
    box.textContent = `解析失败：${results[0].error}`;
    return;
  }

  const opmlBtn = lastBatchOpml
    ? '<button type="button" class="primary sm" id="downloadBatchOpmlBtn">导出本次 OPML</button>'
    : "";

  const rowsHtml = results.map((r) => {
    if (r.status === "error") {
      return `
        <tr>
          <td><span class="badge err">失败</span></td>
          <td colspan="2" class="mono">${escapeHtml(r.input)} — ${escapeHtml(r.error)}</td>
        </tr>
      `;
    }
    if (r.status === "duplicate_in_batch") {
      return `
        <tr>
          <td><span class="badge warn">批内重复</span></td>
          <td colspan="2" class="mono muted">${escapeHtml(r.biz)}</td>
        </tr>
      `;
    }
    const badge = r.status === "created"
      ? '<span class="badge ok">新增</span>'
      : '<span class="badge warn">已存在</span>';
    const a = r.account;
    return `
      <tr>
        <td style="width:74px;">${badge}</td>
        <td>
          <div><strong>${escapeHtml(a.name)}</strong></div>
          <div class="mono muted">${escapeHtml(a.feed_url)}</div>
        </td>
        <td style="width:96px; text-align:right;">
          <button type="button" class="sm" data-copy="${escapeHtml(a.feed_url)}">复制 RSS</button>
        </td>
      </tr>
    `;
  }).join("");

  const queuedCount = Number(data.queued_sync_count || 0);
  const bgNoteHtml = queuedCount > 0
    ? `<div class="muted" style="margin-bottom:8px;">已在后台按防风控节奏逐个抓取 ${queuedCount} 个待抓公众号（自动跳过已有文章的订阅；列表将自动刷新，关闭页面后台也会继续）。</div>`
    : "";

  box.className = data.error_count ? "box warn" : "box ok";
  box.innerHTML = `
    <div class="row" style="justify-content:space-between; margin-bottom:6px;">
      <div>
        <strong>完成</strong>
        <span class="muted" style="margin-left:6px;">共 ${data.total} 条 · 新增 ${data.created_count} · 已存在 ${data.existed_count}${data.error_count ? ` · 失败 ${data.error_count}` : ""}</span>
      </div>
      ${opmlBtn}
    </div>
    ${bgNoteHtml}
    <div class="table-wrap">
      <table>
        <tbody>${rowsHtml}</tbody>
      </table>
    </div>
  `;
}

async function handleGenerate() {
  const raw = $("linksInput").value.trim();
  if (!raw) return;
  if (!isConnected) {
    openModal("token");
    return;
  }

  const btn = $("generateBtn");
  const box = $("genResult");
  btn.disabled = true;
  box.className = "box";
  box.textContent = "正在生成 RSS 链接...";
  box.classList.remove("hidden");

  try {
    const data = await apiFetch("/admin/accounts/batch", {
      method: "POST",
      body: JSON.stringify({ lines: raw, auto_sync: true }),
    });
    renderGenerateResult(data);
    await connectAndLoad();

    // Auto-fetch latest 1 article (and resolve real account name) for single-account additions.
    const results = data.results || [];
    if (results.length > 1 && (data.queued_sync_count ?? 0) > 0) {
      startBgSyncPolling();
    }
    const single = results.length === 1 ? results[0] : null;
    if (
      single &&
      (single.status === "created" || single.status === "existed") &&
      single.account &&
      (single.account.article_count ?? 0) === 0
    ) {
      const slug = single.account.slug;
      const note = $("singleSyncNote");
      if (authStatus !== "ok") {
        if (note) {
          note.textContent = "已生成 RSS 链接；配置微信读书 Cookie 后将自动抓取文章并识别名称。";
          note.classList.remove("hidden");
        }
      } else {
        if (note) {
          note.textContent = "正在自动抓取最新 1 篇并识别公众号名称...";
          note.classList.remove("hidden");
        }
        try {
          const syncRes = await apiFetch(`/admin/sync?slug=${encodeURIComponent(slug)}`, {
            method: "POST",
          });
          await connectAndLoad();
          const refreshed = allAccounts.find((x) => x.slug === slug);
          const syncAcc = (syncRes.accounts || [])[0] || {};
          const displayName = refreshed?.name || syncAcc.name || single.account.name;
          const displayCount = refreshed?.article_count ?? syncAcc.fetched ?? 0;
          const nameEl = $("singleResultName");
          const countEl = $("singleResultCount");
          if (nameEl) nameEl.textContent = displayName;
          if (countEl) countEl.textContent = `已抓 ${displayCount} 篇`;

          if (note) {
            if (syncRes.status === "ok" && (syncAcc.fetched ?? 0) > 0) {
              const renamed = displayName && displayName !== single.account.name;
              note.textContent = renamed
                ? `已自动抓取最新 ${syncAcc.fetched} 篇并识别公众号名称。`
                : `已自动抓取最新 ${syncAcc.fetched} 篇。`;
            } else if (syncRes.status !== "ok") {
              note.textContent = `已生成 RSS 链接；暂未抓到最新文章（${syncRes.status}${syncRes.error ? `：${syncRes.error}` : ""}），将在后台定时重试。`;
            } else {
              note.textContent = "已生成 RSS 链接；暂未抓到最新文章（将在后台定时同步，也可稍后在下方点「抓一次」）。";
            }
          }
        } catch (_) {
          if (note) {
            note.textContent = "已生成 RSS 链接；暂未抓到最新文章（将在后台定时同步，也可稍后在下方点「抓一次」）。";
          }
        }
      }
    }
  } catch (err) {
    box.className = "box err";
    box.textContent = `生成失败：${err.message}`;
  } finally {
    btn.disabled = false;
  }
}

// Header & modal triggers
$("tokenPill").addEventListener("click", () => openModal("token"));
$("cookiePill").addEventListener("click", () => openModal("cookie"));
$("openSettingsBtn").addEventListener("click", () => openModal("settings"));
$("cookieBannerBtn").addEventListener("click", () => openModal("cookie"));

document.querySelectorAll("[data-close-modal]").forEach((btn) => {
  btn.addEventListener("click", closeAllModals);
});
["tokenModal", "cookieModal", "settingsModal"].forEach((id) => {
  $(id).addEventListener("click", (e) => {
    if (e.target === $(id)) closeAllModals();
  });
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    const anyModalOpen = ["tokenModal", "cookieModal", "settingsModal"].some(
      (id) => !$(id).classList.contains("hidden")
    );
    if (anyModalOpen) {
      closeAllModals();
    } else if (editingSlug) {
      editingSlug = null;
      renderAccountsTable();
    } else if (confirmDeleteSlug) {
      confirmDeleteSlug = null;
      renderAccountsTable();
    }
  }
});

// Connect / disconnect
$("quickConnectBtn").addEventListener("click", () => connectAndLoad($("quickTokenInput").value));
$("quickTokenInput").addEventListener("keydown", (e) => {
  if (e.key === "Enter") connectAndLoad($("quickTokenInput").value);
});
$("modalConnectBtn").addEventListener("click", async () => {
  const ok = await connectAndLoad($("modalTokenInput").value);
  if (ok) {
    showToast("已连接服务", "ok");
    closeAllModals();
  }
});
$("modalTokenInput").addEventListener("keydown", async (e) => {
  if (e.key === "Enter") {
    const ok = await connectAndLoad($("modalTokenInput").value);
    if (ok) {
      showToast("已连接服务", "ok");
      closeAllModals();
    }
  }
});
$("disconnectBtn").addEventListener("click", () => {
  localStorage.removeItem(STORAGE_KEY);
  stopBgSyncPolling();
  $("modalTokenInput").value = "";
  $("quickTokenInput").value = "";
  isConnected = false;
  authStatus = "unknown";
  authUpdatedAt = null;
  schedulerMeta = null;
  allAccounts = [];
  editingSlug = null;
  confirmDeleteSlug = null;
  $("modalTokenMsg").textContent = "已清除本地保存的 Token。";
  $("modalTokenMsg").style.color = "var(--muted)";
  updateHeaderState();
  renderAccountsTable();
  showToast("已断开连接");
});

// Hero generator
$("generateBtn").addEventListener("click", handleGenerate);
$("linksInput").addEventListener("input", () => {
  $("clearInputBtn").classList.toggle("hidden", !$("linksInput").value.trim());
  autoResizeLinksInput();
});
$("linksInput").addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
    e.preventDefault();
    handleGenerate();
  }
});
$("clearInputBtn").addEventListener("click", () => {
  $("linksInput").value = "";
  $("clearInputBtn").classList.add("hidden");
  $("genResult").classList.add("hidden");
  autoResizeLinksInput();
  $("linksInput").focus();
});

$("refreshBtn").addEventListener("click", async () => {
  const ok = await connectAndLoad();
  if (ok) showToast("列表已刷新");
});
$("filterInput").addEventListener("input", renderAccountsTable);

// Cookie save / refresh
$("saveCookieBtn").addEventListener("click", async () => {
  const cookie = $("cookieInput").value.trim();
  const msg = $("cookieMsg");
  if (!cookie) return;
  msg.className = "box";
  msg.textContent = "正在保存 Cookie...";
  msg.classList.remove("hidden");
  try {
    const d = await apiFetch("/admin/auth", {
      method: "POST",
      body: JSON.stringify({ cookie }),
    });
    $("cookieInput").value = "";
    const missing = [];
    if (!d.has_wr_vid) missing.push("wr_vid");
    if (!d.has_wr_skey) missing.push("wr_skey");
    msg.className = missing.length ? "box warn" : "box ok";
    msg.textContent = missing.length
      ? `已保存（长度 ${d.cookie_length}），但缺少字段：${missing.join(", ")}`
      : `Cookie 保存成功（长度 ${d.cookie_length}，状态正常）。`;
    await loadAuthStatus();
    showToast(missing.length ? "Cookie 已保存（部分字段缺失）" : "Cookie 已更新", missing.length ? "info" : "ok");
  } catch (err) {
    msg.className = "box err";
    msg.textContent = `保存失败：${err.message}`;
  }
});

$("authRefreshBtn").addEventListener("click", async () => {
  const msg = $("cookieMsg");
  msg.className = "box";
  msg.textContent = "正在访问 /web/shelf 触发续期...";
  msg.classList.remove("hidden");
  try {
    const d = await apiFetch("/admin/auth/refresh", { method: "POST" });
    msg.className = "box ok";
    msg.textContent = `续期成功，已更新字段：${(d.refreshed_keys || []).join(", ") || "无变更（当前会话仍有效）"}`;
    await loadAuthStatus();
    showToast("Cookie 续期成功", "ok");
  } catch (err) {
    msg.className = "box err";
    msg.textContent = `续期失败：${err.message}`;
  }
});

// Runtime settings save
$("saveSettingsBtn").addEventListener("click", async () => {
  const msg = $("settingsMsg");
  const intervalVal = Number($("settingIntervalInput").value);
  if (!Number.isFinite(intervalVal) || intervalVal < 0.5 || intervalVal > 168) {
    msg.className = "box err";
    msg.textContent = "默认抓取间隔需在 0.5 到 168 小时之间。";
    msg.classList.remove("hidden");
    return;
  }
  msg.className = "box";
  msg.textContent = "正在保存设置...";
  msg.classList.remove("hidden");
  try {
    const d = await apiFetch("/admin/settings", {
      method: "PUT",
      body: JSON.stringify({
        sync_interval_hours: intervalVal,
        quiet_hours: $("settingQuietInput").value.trim(),
        feed_title_prefix: $("settingPrefixInput").value,
      }),
    });
    schedulerMeta = d;
    defaultSyncIntervalHours = d.sync_interval_hours;
    $("settingIntervalInput").value = d.sync_interval_hours;
    $("settingQuietInput").value = d.quiet_hours;
    $("settingPrefixInput").value = d.feed_title_prefix;
    msg.className = "box ok";
    msg.textContent = "设置已保存并立即生效（无需重启容器）。";
    renderSchedulerStatus();
    renderAccountsTable();
    showToast("设置已保存并生效", "ok");
  } catch (err) {
    msg.className = "box err";
    msg.textContent = `保存失败：${err.message}`;
  }
});

// Inline rename Enter key support
document.addEventListener("keydown", (e) => {
  const target = e.target;
  if (!(target instanceof HTMLInputElement)) return;
  const slug = target.getAttribute("data-rename-input");
  if (!slug) return;
  if (e.key === "Enter") {
    e.preventDefault();
    submitInlineRename(slug);
  }
});

// Delegated clicks for Copy / Inline Rename / Single & Row Sync / Inline Delete / Batch OPML download
document.addEventListener("click", async (e) => {
  const target = e.target;
  if (!(target instanceof HTMLElement)) return;

  if (target.id === "downloadBatchOpmlBtn") {
    downloadXml(lastBatchOpml, "wechat-rss-batch.opml");
    return;
  }

  const copyVal = target.getAttribute("data-copy");
  if (copyVal) {
    copyText(copyVal, target);
    return;
  }

  const renameTrigger = target.closest("[data-rename-slug]");
  const renameSlug = renameTrigger ? renameTrigger.getAttribute("data-rename-slug") : null;
  if (renameSlug) {
    confirmDeleteSlug = null;
    editingSlug = renameSlug;
    renderAccountsTable();
    return;
  }

  const renameSaveSlug = target.getAttribute("data-rename-save");
  if (renameSaveSlug) {
    await submitInlineRename(renameSaveSlug);
    return;
  }

  if (target.hasAttribute("data-rename-cancel")) {
    editingSlug = null;
    renderAccountsTable();
    return;
  }

  const delSlug = target.getAttribute("data-delete-slug");
  if (delSlug) {
    editingSlug = null;
    confirmDeleteSlug = delSlug;
    renderAccountsTable();
    return;
  }

  if (target.hasAttribute("data-delete-cancel")) {
    confirmDeleteSlug = null;
    renderAccountsTable();
    return;
  }

  const delConfirmSlug = target.getAttribute("data-delete-confirm");
  if (delConfirmSlug) {
    const delName = target.getAttribute("data-delete-name") || delConfirmSlug;
    target.disabled = true;
    try {
      await apiFetch(`/admin/accounts/${encodeURIComponent(delConfirmSlug)}`, {
        method: "DELETE",
      });
      allAccounts = allAccounts.filter((a) => a.slug !== delConfirmSlug);
      confirmDeleteSlug = null;
      renderAccountsTable();
      showToast(`已删除「${delName}」`, "ok");
    } catch (err) {
      target.disabled = false;
      showToast(`删除失败：${err.message}`, "err");
    }
    return;
  }

  const rowSyncSlug = target.getAttribute("data-row-sync-slug");
  if (rowSyncSlug) {
    target.disabled = true;
    target.textContent = "抓取中";
    try {
      const res = await apiFetch(`/admin/sync?slug=${encodeURIComponent(rowSyncSlug)}`, {
        method: "POST",
      });
      const acc = (res.accounts || [])[0] || {};
      if (res.status === "ok") {
        showToast(`抓取完成：新增 ${acc.fetched ?? 0} 篇，跳过 ${acc.skipped ?? 0} 篇`, "ok");
      } else {
        showToast(`抓取结束（${res.status}）${res.error ? `：${res.error}` : ""}`, "err");
      }
      await connectAndLoad();
    } catch (err) {
      showToast(`抓取失败：${err.message}`, "err");
    } finally {
      target.disabled = false;
      target.textContent = "抓一次";
    }
    return;
  }
});

// Delegated change handler for per-account sync frequency
document.addEventListener("change", async (e) => {
  const target = e.target;
  if (!(target instanceof HTMLSelectElement)) return;
  const slug = target.getAttribute("data-freq-slug");
  if (!slug) return;
  const prevVal = target.getAttribute("data-prev-val") || "";
  const nextVal = target.value;
  target.disabled = true;
  try {
    const res = await apiFetch(`/admin/accounts/${encodeURIComponent(slug)}`, {
      method: "PATCH",
      body: JSON.stringify({ sync_interval_hours: nextVal === "" ? null : Number(nextVal) }),
    });
    const updated = res.account;
    allAccounts = allAccounts.map((a) => (a.slug === slug ? updated : a));
    target.setAttribute("data-prev-val", nextVal);
    target.className = nextVal ? "freq-select custom" : "freq-select";
    const label = nextVal === "" ? `默认 (${formatIntervalNum(defaultSyncIntervalHours)}h)` : `每 ${nextVal}h`;
    showToast(`已更新抓取频率为 ${label}`, "ok");
  } catch (err) {
    target.value = prevVal;
    showToast(`更新抓取频率失败：${err.message}`, "err");
  } finally {
    target.disabled = false;
  }
});

// Auto-connect if anonymous admin is enabled or token exists in localStorage
const saved = localStorage.getItem(STORAGE_KEY);
if (ANONYMOUS_ADMIN) {
  connectAndLoad("");
} else if (saved) {
  connectAndLoad(saved);
} else {
  updateHeaderState();
}
</script>
</body>
</html>
"""


def render_admin_ui(*, anonymous_admin: bool, foundry_mode: bool = False) -> str:
    styles_css = _load_styles_css() if foundry_mode else _CACHED_STYLES_CSS
    foundry_head = _FOUNDRY_HEAD_SNIPPET if foundry_mode else ""
    return (
        _ADMIN_UI_TEMPLATE.replace("<!-- __FOUNDRY_HEAD__ -->", foundry_head)
        .replace("/* __BRAND_DNA_AND_THEME__ */", styles_css)
        .replace("__ANONYMOUS_ADMIN__", "true" if anonymous_admin else "false")
    )


ADMIN_UI_HTML = render_admin_ui(anonymous_admin=False, foundry_mode=False)
