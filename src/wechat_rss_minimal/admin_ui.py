# ruff: noqa: E501
from __future__ import annotations

ADMIN_UI_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>wechat-rss-minimal 管理页</title>
  <style>
    :root {
      --bg: #f6f7f9;
      --card: #ffffff;
      --text: #1f2328;
      --muted: #656d76;
      --border: #d0d7de;
      --primary: #0969da;
      --primary-hover: #0550ae;
      --ok-bg: #dafbe1;
      --ok-border: #4ac26b;
      --warn-bg: #fff8c5;
      --warn-border: #d4a72c;
      --err-bg: #ffebe9;
      --err-border: #ff8182;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 24px 16px 48px;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }
    .wrap { max-width: 820px; margin: 0 auto; }
    h1 { font-size: 20px; margin: 0 0 6px; }
    .sub { color: var(--muted); font-size: 13px; margin: 0 0 18px; }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px 18px;
      margin-bottom: 16px;
    }
    .card h2 { font-size: 15px; margin: 0 0 12px; }
    label { display: block; font-size: 13px; font-weight: 600; margin-bottom: 6px; }
    input[type="text"], input[type="password"], select, textarea {
      width: 100%;
      padding: 8px 10px;
      border: 1px solid var(--border);
      border-radius: 6px;
      font-size: 14px;
      background: #fff;
      font-family: inherit;
    }
    textarea { min-height: 110px; resize: vertical; font-size: 13px; }
    .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
    .row > input { flex: 1; min-width: 200px; }
    .grid2 { display: grid; grid-template-columns: 2fr 1fr; gap: 10px; margin-top: 10px; }
    button {
      padding: 8px 14px;
      border: 1px solid var(--border);
      border-radius: 6px;
      background: #fff;
      color: var(--text);
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
    }
    button:hover { background: #f3f4f6; }
    button.primary {
      background: var(--primary);
      border-color: var(--primary);
      color: #fff;
    }
    button.primary:hover { background: var(--primary-hover); }
    button:disabled { opacity: 0.6; cursor: not-allowed; }
    .box {
      margin-top: 12px;
      padding: 12px 14px;
      border-radius: 8px;
      border: 1px solid var(--border);
      font-size: 13px;
    }
    .box.ok { background: var(--ok-bg); border-color: var(--ok-border); }
    .box.warn { background: var(--warn-bg); border-color: var(--warn-border); }
    .box.err { background: var(--err-bg); border-color: var(--err-border); }
    .mono {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 12px;
      word-break: break-all;
    }
    .feed-bar {
      display: flex;
      gap: 8px;
      align-items: center;
      margin-top: 8px;
      background: #fff;
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 6px 8px;
    }
    .feed-bar code { flex: 1; }
    .muted { color: var(--muted); font-size: 12px; }
    .checkbox {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 13px;
      font-weight: 400;
      margin-top: 10px;
      cursor: pointer;
    }
    .badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
      border: 1px solid var(--border);
    }
    .badge.ok { background: var(--ok-bg); border-color: var(--ok-border); }
    .badge.warn { background: var(--warn-bg); border-color: var(--warn-border); }
    .badge.err { background: var(--err-bg); border-color: var(--err-border); }
    table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 10px; }
    th, td { text-align: left; padding: 8px 6px; border-bottom: 1px solid #eaeef2; vertical-align: top; }
    th { color: var(--muted); font-weight: 600; font-size: 12px; }
    .hidden { display: none; }
    .actions { display: flex; gap: 8px; align-items: center; margin-top: 12px; flex-wrap: wrap; }
  </style>
</head>
<body>
<div class="wrap">
  <h1>wechat-rss-minimal</h1>
  <p class="sub">管理微信读书 Cookie、单号查重生成 RSS、批量导入（每批最多 50 个）并导出 OPML。</p>

  <div class="card">
    <h2>管理凭据（ADMIN_TOKEN）</h2>
    <div class="row">
      <input id="tokenInput" type="password" placeholder="输入 .env 中配置的 ADMIN_TOKEN（仅保存在当前浏览器会话）" />
      <button id="saveTokenBtn" class="primary">连接</button>
      <a href="/opml.xml" download="wechat-rss.opml"><button type="button">下载全量 OPML</button></a>
    </div>
    <div id="tokenMsg" class="muted" style="margin-top:6px;"></div>
  </div>

  <div class="card">
    <div class="row" style="justify-content:space-between; margin-bottom:10px;">
      <h2 style="margin:0;">微信读书登录态（weread.qq.com Cookie）</h2>
      <div class="row">
        <span id="authBadge" class="badge">未连接</span>
        <button id="authRefreshBtn" type="button">触发续期</button>
      </div>
    </div>
    <div id="authMeta" class="muted" style="margin-bottom:10px;">连接 ADMIN_TOKEN 后显示当前 Cookie 状态（不会展示 Cookie 原文）。</div>
    <label for="cookieInput">更新微信读书 Cookie（从浏览器 DevTools 复制完整 Cookie 请求头）</label>
    <textarea id="cookieInput" class="mono" style="min-height:68px;" placeholder="wr_vid=...; wr_skey=...; wr_rt=..."></textarea>
    <div class="actions">
      <button id="saveCookieBtn" class="primary" type="button">保存 Cookie</button>
    </div>
    <div id="cookieMsg" class="hidden"></div>
  </div>

  <div class="card">
    <h2>1. 单个查询去重 / 生成 RSS 链接</h2>
    <label for="urlInput">微信文章链接 或 __biz</label>
    <div class="row">
      <input id="urlInput" type="text" placeholder="https://mp.weixin.qq.com/s?__biz=MzA4... 或 MzA4NDEzNTMyMA==" />
      <button id="checkBtn" class="primary">查询是否已存在</button>
    </div>
    <div id="checkResult" class="hidden"></div>

    <div id="createForm" class="hidden" style="margin-top:14px; padding-top:12px; border-top:1px solid #eaeef2;">
      <div class="grid2">
        <div>
          <label for="nameInput">公众号名称</label>
          <input id="nameInput" type="text" placeholder="例如：六神磊磊读金庸" />
        </div>
        <div>
          <label for="catSelect">Miniflux 分类</label>
          <select id="catSelect">
            <option value="essay">essay（默认）</option>
            <option value="news_flash">news_flash</option>
            <option value="news_report">news_report</option>
          </select>
        </div>
      </div>
      <label class="checkbox">
        <input id="syncNowCheck" type="checkbox" />
        导入后立即抓取 1 篇最新文章（不勾选则等待定时任务抓取）
      </label>
      <div class="actions">
        <button id="createBtn" class="primary">确认导入并生成 RSS</button>
      </div>
      <div id="createResult" class="hidden"></div>
    </div>
  </div>

  <div class="card">
    <h2>2. 批量导入公众号（每批最多 50 个，可导出本次 OPML）</h2>
    <label for="batchInput">每行一条：文章长链 / 短链 / __biz，或 <span class="mono">链接或__biz,公众号名,分类</span></label>
    <textarea id="batchInput" class="mono" placeholder="MzA4NDEzNTMyMA==,六神磊磊读金庸,essay&#10;https://mp.weixin.qq.com/s?__biz=MzA4..."></textarea>
    <div class="actions">
      <label style="margin:0; font-weight:400;">默认分类：</label>
      <select id="batchCatSelect" style="width:150px;">
        <option value="essay">essay（默认）</option>
        <option value="news_flash">news_flash</option>
        <option value="news_report">news_report</option>
      </select>
      <button id="batchBtn" class="primary" type="button">批量导入并生成 OPML</button>
      <button id="downloadBatchOpmlBtn" type="button" class="hidden">下载本次 OPML</button>
    </div>
    <div class="muted" style="margin-top:6px;">批量导入仅入库并自动跳过已存在的公众号，不会立即触发微信读书抓取（避免集中请求触发风控）。</div>
    <div id="batchResult" class="hidden"></div>
  </div>

  <div class="card">
    <div class="row" style="justify-content:space-between;">
      <h2 style="margin:0;">已导入公众号（<span id="accCount">0</span>）</h2>
      <div class="row">
        <input id="filterInput" type="text" placeholder="按名称或 __biz 搜索..." style="width:200px;" />
        <button id="refreshBtn" type="button">刷新</button>
      </div>
    </div>
    <table>
      <thead>
        <tr>
          <th>公众号</th>
          <th>分类</th>
          <th>已抓文章</th>
          <th>RSS 链接</th>
        </tr>
      </thead>
      <tbody id="accTableBody">
        <tr><td colspan="4" class="muted">请先在上方输入 ADMIN_TOKEN 并点击「连接」</td></tr>
      </tbody>
    </table>
  </div>
</div>

<script>
const STORAGE_KEY = "wechat_rss_admin_token";
let currentBiz = null;
let allAccounts = [];
let lastBatchOpml = "";

const $ = (id) => document.getElementById(id);

function getToken() {
  return $("tokenInput").value.trim() || sessionStorage.getItem(STORAGE_KEY) || "";
}

function setTokenMsg(text, isErr = false) {
  const el = $("tokenMsg");
  el.textContent = text;
  el.style.color = isErr ? "#cf222e" : "#656d76";
}

async function apiFetch(path, options = {}) {
  const token = getToken();
  const headers = Object.assign(
    { "Content-Type": "application/json", "X-Admin-Token": token },
    options.headers || {}
  );
  const resp = await fetch(path, Object.assign({}, options, { headers }));
  let data = null;
  try { data = await resp.json(); } catch (_) {}
  if (!resp.ok) {
    const detail = (data && data.detail) ? data.detail : `HTTP ${resp.status}`;
    throw new Error(detail);
  }
  return data;
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

async function copyText(text, btn) {
  try {
    await navigator.clipboard.writeText(text);
    const old = btn.textContent;
    btn.textContent = "已复制";
    setTimeout(() => { btn.textContent = old; }, 1200);
  } catch (_) {
    prompt("请手动复制：", text);
  }
}

function renderFeedBar(feedUrl) {
  return `
    <div class="feed-bar">
      <code class="mono">${escapeHtml(feedUrl)}</code>
      <button type="button" onclick="copyText('${escapeHtml(feedUrl)}', this)">复制 RSS 链接</button>
    </div>
  `;
}

function formatTs(ts) {
  if (!ts) return "-";
  try { return new Date(ts * 1000).toLocaleString(); } catch (_) { return String(ts); }
}

async function loadAuthStatus() {
  try {
    const d = await apiFetch("/admin/auth/status", { method: "GET" });
    const badge = $("authBadge");
    badge.textContent = d.status;
    badge.className = "badge " + (d.status === "ok" ? "ok" : (d.status === "unconfigured" ? "warn" : "err"));
    const flags = [
      `wr_vid: ${d.has_wr_vid ? "✓" : "✗"}`,
      `wr_skey: ${d.has_wr_skey ? "✓" : "✗"}`,
      `wr_rt: ${d.has_wr_rt ? "✓" : "✗"}`,
      `长度: ${d.cookie_length}`,
      `更新于: ${formatTs(d.updated_at)}`,
    ].join(" ｜ ");
    $("authMeta").textContent = d.last_error ? `${flags} ｜ 最近错误: ${d.last_error}` : flags;
  } catch (err) {
    $("authBadge").textContent = "未授权";
    $("authBadge").className = "badge err";
    $("authMeta").textContent = `无法读取登录态：${err.message}`;
  }
}

function renderAccountsTable() {
  const q = $("filterInput").value.trim().toLowerCase();
  const filtered = allAccounts.filter((a) =>
    !q || a.name.toLowerCase().includes(q) || a.biz.toLowerCase().includes(q)
  );
  $("accCount").textContent = String(allAccounts.length);
  const tbody = $("accTableBody");
  if (!filtered.length) {
    tbody.innerHTML = '<tr><td colspan="4" class="muted">暂无匹配的公众号</td></tr>';
    return;
  }
  tbody.innerHTML = filtered.map((a) => `
    <tr>
      <td>
        <div><strong>${escapeHtml(a.name)}</strong></div>
        <div class="mono muted">${escapeHtml(a.biz)}</div>
      </td>
      <td>${escapeHtml(a.category)}</td>
      <td>${a.article_count ?? 0}</td>
      <td>
        <button type="button" onclick="copyText('${escapeHtml(a.feed_url)}', this)">复制 RSS</button>
      </td>
    </tr>
  `).join("");
}

async function loadAccounts() {
  try {
    const data = await apiFetch("/admin/accounts", { method: "GET" });
    allAccounts = data.accounts || [];
    renderAccountsTable();
    setTokenMsg(`已连接，当前共 ${allAccounts.length} 个公众号。`);
    await loadAuthStatus();
  } catch (err) {
    setTokenMsg(`连接失败：${err.message}`, true);
  }
}

$("saveTokenBtn").addEventListener("click", () => {
  const t = $("tokenInput").value.trim();
  if (t) sessionStorage.setItem(STORAGE_KEY, t);
  loadAccounts();
});

$("refreshBtn").addEventListener("click", loadAccounts);
$("filterInput").addEventListener("input", renderAccountsTable);

$("saveCookieBtn").addEventListener("click", async () => {
  const cookie = $("cookieInput").value.trim();
  const msg = $("cookieMsg");
  if (!cookie) return;
  msg.className = "box";
  msg.textContent = "正在保存 Cookie...";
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
      : `Cookie 保存成功（长度 ${d.cookie_length}，wr_vid/wr_skey 完整，auth_status=ok）。`;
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
  try {
    const d = await apiFetch("/admin/auth/refresh", { method: "POST" });
    msg.className = "box ok";
    msg.textContent = `续期成功，已更新字段：${(d.refreshed_keys || []).join(", ") || "（无变更，当前会话仍有效）"}`;
    await loadAuthStatus();
  } catch (err) {
    msg.className = "box err";
    msg.textContent = `续期失败：${err.message}`;
  }
});

$("checkBtn").addEventListener("click", async () => {
  const input = $("urlInput").value.trim();
  if (!input) return;
  const resBox = $("checkResult");
  const createForm = $("createForm");
  const createRes = $("createResult");
  resBox.className = "box";
  resBox.textContent = "正在解析并查重...";
  createForm.classList.add("hidden");
  createRes.classList.add("hidden");
  currentBiz = null;

  try {
    const data = await apiFetch("/admin/accounts/check", {
      method: "POST",
      body: JSON.stringify({ input }),
    });
    if (data.exists) {
      const a = data.account;
      resBox.className = "box ok";
      resBox.innerHTML = `
        <div><strong>该公众号已存在，无需重复导入</strong></div>
        <div class="muted" style="margin-top:4px;">
          名称：${escapeHtml(a.name)} ｜ 分类：${escapeHtml(a.category)} ｜ 已抓文章：${a.article_count ?? 0} 篇 ｜ __biz：<span class="mono">${escapeHtml(a.biz)}</span>
        </div>
        ${renderFeedBar(a.feed_url)}
      `;
    } else {
      currentBiz = data.biz;
      resBox.className = "box warn";
      resBox.innerHTML = `
        <div><strong>未导入过该公众号，可以新增</strong></div>
        <div class="muted" style="margin-top:4px;">
          __biz：<span class="mono">${escapeHtml(data.biz)}</span> ｜ 预计 RSS：<span class="mono">${escapeHtml(data.feed_url)}</span>
        </div>
      `;
      $("nameInput").value = data.suggested_name || "";
      createForm.classList.remove("hidden");
      $("nameInput").focus();
    }
  } catch (err) {
    resBox.className = "box err";
    resBox.textContent = `解析失败：${err.message}`;
  }
});

$("createBtn").addEventListener("click", async () => {
  if (!currentBiz) return;
  const name = $("nameInput").value.trim();
  if (!name) {
    alert("请填写公众号名称");
    return;
  }
  const category = $("catSelect").value;
  const sync_now = $("syncNowCheck").checked;
  const btn = $("createBtn");
  const createRes = $("createResult");
  btn.disabled = true;
  createRes.className = "box";
  createRes.textContent = sync_now ? "正在导入并抓取最新 1 篇文章..." : "正在导入...";

  try {
    const data = await apiFetch("/admin/accounts", {
      method: "POST",
      body: JSON.stringify({ biz: currentBiz, name, category, sync_now }),
    });
    const a = data.account;
    const syncNote = data.sync_result
      ? `<div class="muted" style="margin-top:6px;">立即抓取状态：${escapeHtml(data.sync_result.status || "ok")}</div>`
      : "";
    createRes.className = "box ok";
    createRes.innerHTML = `
      <div><strong>${data.created ? "导入成功！" : "该公众号已存在，直接返回现有链接："}</strong></div>
      ${renderFeedBar(a.feed_url)}
      ${syncNote}
    `;
    await loadAccounts();
  } catch (err) {
    createRes.className = "box err";
    createRes.textContent = `导入失败：${err.message}`;
  } finally {
    btn.disabled = false;
  }
});

$("batchBtn").addEventListener("click", async () => {
  const lines = $("batchInput").value.trim();
  if (!lines) return;
  const default_category = $("batchCatSelect").value;
  const btn = $("batchBtn");
  const dlBtn = $("downloadBatchOpmlBtn");
  const resBox = $("batchResult");
  btn.disabled = true;
  dlBtn.classList.add("hidden");
  lastBatchOpml = "";
  resBox.className = "box";
  resBox.textContent = "正在批量解析并导入...";

  try {
    const data = await apiFetch("/admin/accounts/batch", {
      method: "POST",
      body: JSON.stringify({ lines, default_category }),
    });
    lastBatchOpml = data.batch_opml_xml || "";
    if (lastBatchOpml) dlBtn.classList.remove("hidden");

    const rowsHtml = (data.results || []).map((r) => {
      if (r.status === "error") {
        return `<tr><td>#${r.line}</td><td><span class="badge err">失败</span></td><td class="mono">${escapeHtml(r.error)}</td></tr>`;
      }
      if (r.status === "duplicate_in_batch") {
        return `<tr><td>#${r.line}</td><td><span class="badge warn">批内重复</span></td><td class="mono">${escapeHtml(r.biz)}</td></tr>`;
      }
      const badge = r.status === "created" ? '<span class="badge ok">新增</span>' : '<span class="badge warn">已存在</span>';
      const a = r.account;
      return `<tr><td>#${r.line}</td><td>${badge}</td><td><strong>${escapeHtml(a.name)}</strong> <span class="mono muted">${escapeHtml(a.feed_url)}</span></td></tr>`;
    }).join("");

    resBox.className = data.error_count ? "box warn" : "box ok";
    resBox.innerHTML = `
      <div><strong>批量处理完成：</strong>共 ${data.total} 条 ｜ 新增 ${data.created_count} ｜ 已存在 ${data.existed_count} ｜ 失败 ${data.error_count}</div>
      <table>
        <thead><tr><th>行</th><th>结果</th><th>详情</th></tr></thead>
        <tbody>${rowsHtml}</tbody>
      </table>
    `;
    await loadAccounts();
  } catch (err) {
    resBox.className = "box err";
    resBox.textContent = `批量导入失败：${err.message}`;
  } finally {
    btn.disabled = false;
  }
});

$("downloadBatchOpmlBtn").addEventListener("click", () => {
  if (!lastBatchOpml) return;
  const blob = new Blob([lastBatchOpml], { type: "application/xml;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "wechat-rss-batch.opml";
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
});

const saved = sessionStorage.getItem(STORAGE_KEY);
if (saved) {
  $("tokenInput").value = saved;
  loadAccounts();
}
</script>
</body>
</html>
"""
