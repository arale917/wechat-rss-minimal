# ruff: noqa: E501
from __future__ import annotations

ADMIN_UI_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>wechat-rss-minimal</title>
  <style>
    :root {
      --bg: #f6f8fa;
      --card: #ffffff;
      --text: #1f2328;
      --muted: #656d76;
      --border: #d8dee4;
      --border-soft: #eaeef2;
      --primary: #0969da;
      --primary-hover: #0550ae;
      --ok: #1a7f37;
      --ok-bg: #dafbe1;
      --ok-border: #82e596;
      --warn: #9a6700;
      --warn-bg: #fff8c5;
      --warn-border: #e5c65b;
      --err: #cf222e;
      --err-bg: #ffebe9;
      --err-border: #ff9c9d;
      --shadow: 0 1px 2px rgba(31, 35, 40, 0.04);
      --shadow-lg: 0 16px 40px rgba(31, 35, 40, 0.16);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 20px 16px 56px;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
    }
    .wrap { max-width: 780px; margin: 0 auto; }

    /* Top Header */
    .topbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
      margin-bottom: 18px;
    }
    .brand {
      display: flex;
      align-items: baseline;
      gap: 10px;
      flex-wrap: wrap;
    }
    .brand h1 {
      font-size: 19px;
      font-weight: 700;
      letter-spacing: -0.01em;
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
      transition: background 0.15s, border-color 0.15s;
    }
    .pill:hover { background: #f3f4f6; border-color: #afb8c1; }
    .dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #8c959f;
      flex-shrink: 0;
    }
    .dot.ok { background: var(--ok); }
    .dot.warn { background: #d4a72c; }
    .dot.err { background: var(--err); }

    /* Cards & Banners */
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px 20px;
      margin-bottom: 16px;
      box-shadow: var(--shadow);
    }
    .card-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      margin-bottom: 12px;
    }
    .card-head h2 {
      font-size: 15px;
      font-weight: 600;
      margin: 0;
    }
    .banner {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      padding: 10px 14px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--card);
      margin-bottom: 14px;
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
    input[type="text"], input[type="password"], textarea {
      width: 100%;
      padding: 9px 11px;
      border: 1px solid var(--border);
      border-radius: 8px;
      font-size: 14px;
      background: #fff;
      color: var(--text);
      font-family: inherit;
      outline: none;
      transition: border-color 0.15s, box-shadow 0.15s;
    }
    input[type="text"]:focus, input[type="password"]:focus, textarea:focus {
      border-color: var(--primary);
      box-shadow: 0 0 0 3px rgba(9, 105, 218, 0.12);
    }
    textarea {
      min-height: 96px;
      resize: vertical;
      font-size: 13px;
      line-height: 1.55;
    }

    button {
      padding: 7px 13px;
      border: 1px solid var(--border);
      border-radius: 8px;
      background: #fff;
      color: var(--text);
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
      transition: background 0.15s, border-color 0.15s;
    }
    button:hover { background: #f3f4f6; }
    button.primary {
      background: var(--primary);
      border-color: var(--primary);
      color: #fff;
    }
    button.primary:hover { background: var(--primary-hover); }
    button.ghost {
      border-color: transparent;
      background: transparent;
      color: var(--muted);
      padding: 4px 8px;
      font-weight: 500;
    }
    button.ghost:hover { background: #f3f4f6; color: var(--text); }
    button.sm { padding: 4px 10px; font-size: 12px; border-radius: 6px; }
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
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 12px;
      word-break: break-all;
    }
    .hidden { display: none !important; }

    /* Feedback Boxes */
    .box {
      margin-top: 14px;
      padding: 12px 14px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: #f8fafc;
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
      background: #fff;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 7px 10px;
      flex-wrap: wrap;
    }
    .feed-bar code { flex: 1; min-width: 180px; }

    .badge {
      display: inline-block;
      padding: 1px 8px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 600;
      border: 1px solid var(--border);
      background: #fff;
      vertical-align: middle;
    }
    .badge.ok { background: var(--ok-bg); border-color: var(--ok-border); color: var(--ok); }
    .badge.warn { background: var(--warn-bg); border-color: var(--warn-border); color: var(--warn); }
    .badge.err { background: var(--err-bg); border-color: var(--err-border); color: var(--err); }

    /* Tables */
    .table-wrap { width: 100%; overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 6px; }
    th, td {
      text-align: left;
      padding: 10px 8px;
      border-bottom: 1px solid var(--border-soft);
      vertical-align: middle;
    }
    th { color: var(--muted); font-weight: 600; font-size: 12px; }
    tr:last-child td { border-bottom: none; }
    .acc-name-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
    .col-freq { width: 102px; text-align: center; }
    .col-count { width: 84px; text-align: center; }
    .col-act { width: 110px; text-align: right; }
    .freq-select {
      font-size: 12px;
      padding: 4px 6px;
      border: 1px solid var(--border);
      border-radius: 6px;
      background: #fff;
      color: var(--text);
      cursor: pointer;
    }
    .freq-select.custom {
      border-color: var(--primary);
      background: var(--primary-soft, #eff6ff);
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
      width: 190px;
      padding: 6px 10px;
      font-size: 13px;
    }

    /* Settings Modal */
    .modal-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(31, 35, 40, 0.45);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 16px;
      z-index: 1000;
    }
    .modal {
      width: 100%;
      max-width: 540px;
      max-height: 90vh;
      overflow-y: auto;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      box-shadow: var(--shadow-lg);
      padding: 18px 20px 20px;
    }
    .modal-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 14px;
    }
    .modal-head h2 { margin: 0; font-size: 16px; }
    .modal-section {
      padding-top: 14px;
      margin-top: 14px;
      border-top: 1px solid var(--border-soft);
    }
    .modal-section:first-of-type { padding-top: 0; margin-top: 0; border-top: none; }
    .modal-section h3 { font-size: 14px; margin: 0 0 8px; }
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
      <button id="tokenPill" class="pill" type="button" title="配置 ADMIN_TOKEN">
        <span id="tokenDot" class="dot"></span>
        <span id="tokenPillText">未连接</span>
      </button>
      <button id="cookiePill" class="pill" type="button" title="管理微信读书 Cookie">
        <span id="cookieDot" class="dot"></span>
        <span id="cookiePillText">Cookie 未知</span>
      </button>
      <button id="openSettingsBtn" class="sm" type="button">设置</button>
    </div>
  </header>

  <!-- Inline Connect Banner (auto-hides once connected) -->
  <div id="connectBanner" class="banner">
    <div class="banner-inline">
      <input id="quickTokenInput" type="password" placeholder="输入 .env 中的 ADMIN_TOKEN 连接服务（保存在当前浏览器）" />
      <button id="quickConnectBtn" class="primary" type="button">连接</button>
    </div>
    <div id="quickTokenMsg" class="muted hidden" style="width:100%;"></div>
  </div>

  <!-- Cookie Warning Banner (only shown when connected and Cookie needs attention) -->
  <div id="cookieBanner" class="banner warn hidden">
    <span id="cookieBannerText">尚未配置微信读书 Cookie，可先生成 RSS，配置后即可自动抓文。</span>
    <button id="cookieBannerBtn" class="sm" type="button">配置 Cookie</button>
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
      placeholder="粘贴 1 个或多个微信文章链接 / __biz（支持换行或空格分隔）&#10;例如：https://mp.weixin.qq.com/s?__biz=MzA4NDEzNTMyMA==&amp;mid=..."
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
            <th class="col-act">RSS 链接</th>
          </tr>
        </thead>
        <tbody id="accTableBody">
          <tr><td colspan="4" class="muted">请先连接 ADMIN_TOKEN</td></tr>
        </tbody>
      </table>
    </div>
  </section>
</div>

<!-- Settings Modal (ADMIN_TOKEN & WeRead Cookie) -->
<div id="settingsModal" class="modal-backdrop hidden" role="dialog" aria-modal="true" aria-labelledby="settingsTitle">
  <div class="modal">
    <div class="modal-head">
      <h2 id="settingsTitle">服务设置</h2>
      <button id="closeSettingsBtn" class="ghost" type="button" aria-label="关闭">✕</button>
    </div>

    <div class="modal-section">
      <h3>管理凭据（ADMIN_TOKEN）</h3>
      <div class="row">
        <input id="modalTokenInput" type="password" style="flex:1; min-width:180px;" placeholder="输入 .env 中配置的 ADMIN_TOKEN" />
        <button id="modalConnectBtn" class="primary" type="button">连接</button>
        <button id="disconnectBtn" class="sm" type="button">断开</button>
      </div>
      <div id="modalTokenMsg" class="muted" style="margin-top:6px;">保存在当前浏览器的 localStorage 中，下次打开自动连接。</div>
    </div>

    <div class="modal-section">
      <div class="row" style="justify-content:space-between; margin-bottom:8px;">
        <h3 style="margin:0;">微信读书 Cookie（weread.qq.com）</h3>
        <div class="row">
          <span id="authBadge" class="badge">未连接</span>
          <button id="authRefreshBtn" class="sm" type="button">触发续期</button>
        </div>
      </div>
      <div id="authMeta" class="muted" style="margin-bottom:10px;">连接后显示当前 Cookie 状态（不会展示 Cookie 原文）。</div>
      <label for="cookieInput">粘贴完整 Cookie 请求头</label>
      <textarea id="cookieInput" class="mono" style="min-height:74px;" placeholder="wr_vid=...; wr_skey=...; wr_rt=..."></textarea>
      <div class="row" style="margin-top:10px;">
        <button id="saveCookieBtn" class="primary" type="button">保存 Cookie</button>
      </div>
      <div id="cookieMsg" class="hidden"></div>
    </div>

    <div class="modal-section">
      <h3>抓取与输出设置</h3>
      <div style="margin-bottom:12px;">
        <label for="settingIntervalInput">默认抓取间隔（小时）</label>
        <input id="settingIntervalInput" type="number" min="0.5" max="168" step="0.5" placeholder="6" />
        <div class="muted" style="margin-top:4px;">所有设为“默认”的公众号每隔 N 小时抓取一次（0.5–168），单号自定义频率不受影响。</div>
      </div>
      <div style="margin-bottom:12px;">
        <label for="settingQuietInput">静默时段</label>
        <input id="settingQuietInput" type="text" class="mono" placeholder="00:30-07:30" />
        <div class="muted" style="margin-top:4px;">该时间段内暂停自动抓取（北京时间，默认 00:30-07:30 模拟真人作息；留空则全天抓取）。</div>
      </div>
      <div style="margin-bottom:12px;">
        <label for="settingPrefixInput">RSS 标题前缀</label>
        <input id="settingPrefixInput" type="text" placeholder="公众号-" />
        <div class="muted" style="margin-top:4px;">显示在 RSS 阅读器中的频道名前缀，留空则直接显示公众号原名。</div>
      </div>
      <div class="row">
        <button id="saveSettingsBtn" class="primary" type="button">保存设置</button>
      </div>
      <div id="settingsMsg" class="hidden"></div>
    </div>
  </div>
</div>

<script>
const STORAGE_KEY = "wechat_rss_admin_token";
const ANONYMOUS_ADMIN = __ANONYMOUS_ADMIN__;
let isConnected = false;
let authStatus = "unknown";
let allAccounts = [];
let lastBatchOpml = "";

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

function openSettings(focusTarget) {
  $("settingsModal").classList.remove("hidden");
  $("modalTokenInput").value = getToken();
  if (focusTarget === "cookie") {
    $("cookieInput").focus();
  } else {
    $("modalTokenInput").focus();
  }
}

function closeSettings() {
  $("settingsModal").classList.add("hidden");
}

function updateHeaderState() {
  const tokenDot = $("tokenDot");
  const tokenText = $("tokenPillText");
  if (isConnected) {
    tokenDot.className = "dot ok";
    tokenText.textContent = ANONYMOUS_ADMIN ? "已连接（免密）" : "已连接";
    $("connectBanner").classList.add("hidden");
  } else {
    tokenDot.className = "dot warn";
    tokenText.textContent = "未连接";
    $("connectBanner").classList.remove("hidden");
  }

  const cookieDot = $("cookieDot");
  const cookieText = $("cookiePillText");
  const banner = $("cookieBanner");
  const bannerText = $("cookieBannerText");

  if (!isConnected) {
    cookieDot.className = "dot";
    cookieText.textContent = "Cookie 未知";
    banner.classList.add("hidden");
    return;
  }

  if (authStatus === "ok") {
    cookieDot.className = "dot ok";
    cookieText.textContent = "Cookie 正常";
    banner.classList.add("hidden");
  } else if (authStatus === "unconfigured") {
    cookieDot.className = "dot warn";
    cookieText.textContent = "未配置 Cookie";
    banner.className = "banner warn";
    bannerText.textContent = "尚未配置微信读书 Cookie（可先生成 RSS，配置后即可定时抓取文章）。";
  } else {
    cookieDot.className = "dot err";
    cookieText.textContent = authStatus === "rate_limited" ? "Cookie 限流" : "Cookie 已过期";
    banner.className = "banner err";
    bannerText.textContent = "微信读书 Cookie 已过期或触发限流，请更新 Cookie 以恢复抓取。";
  }
}

async function loadRuntimeSettings() {
  try {
    const d = await apiFetch("/admin/settings", { method: "GET" });
    $("settingIntervalInput").value = d.sync_interval_hours ?? 6;
    $("settingQuietInput").value = d.quiet_hours ?? "";
    $("settingPrefixInput").value = d.feed_title_prefix ?? "";
  } catch (_) {}
}

async function loadAuthStatus() {
  try {
    const d = await apiFetch("/admin/auth/status", { method: "GET" });
    authStatus = d.status || "unknown";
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
    $("authBadge").textContent = "未授权";
    $("authBadge").className = "badge err";
    $("authMeta").textContent = `无法读取登录态：${err.message}`;
  }
  updateHeaderState();
}

function renderFreqSelect(account) {
  const presets = [
    ["", "默认"],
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
  tbody.innerHTML = filtered.map((a) => `
    <tr>
      <td>
        <div class="acc-name-row">
          <strong>${escapeHtml(a.name)}</strong>
          <button type="button" class="ghost sm" data-rename-slug="${escapeHtml(a.slug)}" data-rename-name="${escapeHtml(a.name)}">改名</button>
        </div>
        <div class="mono muted">${escapeHtml(a.biz)}</div>
      </td>
      <td class="col-freq">${renderFreqSelect(a)}</td>
      <td class="col-count">${a.article_count ?? 0}</td>
      <td class="col-act">
        <button type="button" class="sm" data-copy="${escapeHtml(a.feed_url)}">复制 RSS</button>
      </td>
    </tr>
  `).join("");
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

  // Single valid item -> clean focused card with prominent RSS link bar
  const validItems = results.filter((r) => r.status === "created" || r.status === "existed");
  if (results.length === 1 && validItems.length === 1) {
    const item = validItems[0];
    const a = item.account;
    const isNew = item.status === "created";
    const badge = isNew
      ? '<span class="badge ok">新增</span>'
      : '<span class="badge warn">已存在</span>';
    const syncBtn = (authStatus === "ok" && (a.article_count ?? 0) === 0)
      ? `<button type="button" class="sm" data-sync-slug="${escapeHtml(a.slug)}">立即抓取 1 篇</button>`
      : "";

    box.className = "box ok";
    box.innerHTML = `
      <div class="row" style="justify-content:space-between;">
        <div class="row">
          <strong>${escapeHtml(a.name)}</strong>
          ${badge}
          <span class="muted">已抓 ${a.article_count ?? 0} 篇</span>
        </div>
        ${syncBtn}
      </div>
      <div class="feed-bar">
        <code class="mono">${escapeHtml(a.feed_url)}</code>
        <button type="button" class="primary sm" data-copy="${escapeHtml(a.feed_url)}">复制 RSS 链接</button>
      </div>
      <div id="singleSyncNote" class="muted hidden" style="margin-top:8px;"></div>
    `;
    return;
  }

  // Single error -> direct error message
  if (results.length === 1 && results[0].status === "error") {
    box.className = "box err";
    box.textContent = `解析失败：${results[0].error}`;
    return;
  }

  // Multiple items -> compact table + single "导出本次 OPML" button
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
        <td class="col-act">
          <button type="button" class="sm" data-copy="${escapeHtml(a.feed_url)}">复制 RSS</button>
        </td>
      </tr>
    `;
  }).join("");

  box.className = data.error_count ? "box warn" : "box ok";
  box.innerHTML = `
    <div class="row" style="justify-content:space-between; margin-bottom:6px;">
      <div>
        <strong>完成</strong>
        <span class="muted" style="margin-left:6px;">共 ${data.total} 条 · 新增 ${data.created_count} · 已存在 ${data.existed_count}${data.error_count ? ` · 失败 ${data.error_count}` : ""}</span>
      </div>
      ${opmlBtn}
    </div>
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
    openSettings("token");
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
      body: JSON.stringify({ lines: raw }),
    });
    renderGenerateResult(data);
    await connectAndLoad();
  } catch (err) {
    box.className = "box err";
    box.textContent = `生成失败：${err.message}`;
  } finally {
    btn.disabled = false;
  }
}

// Event Listeners
$("tokenPill").addEventListener("click", () => openSettings("token"));
$("cookiePill").addEventListener("click", () => openSettings("cookie"));
$("openSettingsBtn").addEventListener("click", () => openSettings("token"));
$("cookieBannerBtn").addEventListener("click", () => openSettings("cookie"));
$("closeSettingsBtn").addEventListener("click", closeSettings);
$("settingsModal").addEventListener("click", (e) => {
  if (e.target === $("settingsModal")) closeSettings();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("settingsModal").classList.contains("hidden")) {
    closeSettings();
  }
});

$("quickConnectBtn").addEventListener("click", () => connectAndLoad($("quickTokenInput").value));
$("quickTokenInput").addEventListener("keydown", (e) => {
  if (e.key === "Enter") connectAndLoad($("quickTokenInput").value);
});
$("modalConnectBtn").addEventListener("click", () => connectAndLoad($("modalTokenInput").value));
$("modalTokenInput").addEventListener("keydown", (e) => {
  if (e.key === "Enter") connectAndLoad($("modalTokenInput").value);
});
$("disconnectBtn").addEventListener("click", () => {
  localStorage.removeItem(STORAGE_KEY);
  $("modalTokenInput").value = "";
  $("quickTokenInput").value = "";
  isConnected = false;
  authStatus = "unknown";
  allAccounts = [];
  $("modalTokenMsg").textContent = "已清除本地保存的 Token。";
  $("modalTokenMsg").style.color = "var(--muted)";
  updateHeaderState();
  renderAccountsTable();
});

$("generateBtn").addEventListener("click", handleGenerate);
$("linksInput").addEventListener("input", () => {
  $("clearInputBtn").classList.toggle("hidden", !$("linksInput").value.trim());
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
  $("linksInput").focus();
});

$("refreshBtn").addEventListener("click", () => connectAndLoad());
$("filterInput").addEventListener("input", renderAccountsTable);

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
  } catch (err) {
    msg.className = "box err";
    msg.textContent = `续期失败：${err.message}`;
  }
});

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
    $("settingIntervalInput").value = d.sync_interval_hours;
    $("settingQuietInput").value = d.quiet_hours;
    $("settingPrefixInput").value = d.feed_title_prefix;
    msg.className = "box ok";
    msg.textContent = "设置已保存并立即生效（无需重启容器）。";
  } catch (err) {
    msg.className = "box err";
    msg.textContent = `保存失败：${err.message}`;
  }
});

// Delegated clicks for Copy / Rename / Single Sync / Batch OPML download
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

  const renameSlug = target.getAttribute("data-rename-slug");
  if (renameSlug) {
    const oldName = target.getAttribute("data-rename-name") || "";
    const nextName = prompt("请输入新的公众号名称：", oldName);
    if (!nextName || nextName.trim() === oldName) return;
    try {
      await apiFetch(`/admin/accounts/${encodeURIComponent(renameSlug)}`, {
        method: "PATCH",
        body: JSON.stringify({ name: nextName.trim() }),
      });
      await connectAndLoad();
    } catch (err) {
      alert(`改名失败：${err.message}`);
    }
    return;
  }

  const syncSlug = target.getAttribute("data-sync-slug");
  if (syncSlug) {
    target.disabled = true;
    target.textContent = "抓取中...";
    const note = $("singleSyncNote");
    if (note) {
      note.textContent = "正在通过微信读书抓取最新 1 篇文章...";
      note.classList.remove("hidden");
    }
    try {
      const res = await apiFetch(`/admin/sync?slug=${encodeURIComponent(syncSlug)}`, {
        method: "POST",
      });
      if (note) {
        const acc = (res.accounts || [])[0] || {};
        note.textContent = res.status === "ok"
          ? `抓取完成：新增 ${acc.fetched ?? 0} 篇，跳过 ${acc.skipped ?? 0} 篇${acc.name ? `（名称已同步为 ${acc.name}）` : ""}`
          : `抓取结束（状态：${res.status}）${res.error ? `：${res.error}` : ""}`;
      }
      await connectAndLoad();
    } catch (err) {
      if (note) {
        note.textContent = `抓取失败：${err.message}`;
        note.style.color = "var(--err)";
      }
    } finally {
      target.disabled = false;
      target.textContent = "立即抓取 1 篇";
    }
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
  } catch (err) {
    target.value = prevVal;
    alert(`更新抓取频率失败：${err.message}`);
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
