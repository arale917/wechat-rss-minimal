<div align="center">

# wechat-rss-minimal

**极简、稳定的微信公众号转全文 RSS 2.0 / OPML 2.0 自托管服务**

直连微信读书 Web（`weread.qq.com`），零第三方中转、零浏览器依赖、全程网页操作的极简管理台。<br/>
一条命令或一键云端部署，3 分钟把微信公众号稳定接进你的 RSS 阅读器。

[![Status](https://img.shields.io/badge/2026.12-实测可用-2ea44f)](#为什么选它)
[![Docker](https://img.shields.io/badge/docker-amd64%20%7C%20arm64-2496ED?logo=docker&logoColor=white)](https://github.com/arale917/wechat-rss-minimal/pkgs/container/wechat-rss-minimal)
[![Python](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)](#本地开发与参与贡献)
[![License](https://img.shields.io/github/license/arale917/wechat-rss-minimal)](./LICENSE)

[快速开始](#快速开始) · [为什么选它](#为什么选它) · [使用方式](#使用方式) · [Roadmap](#roadmap) · [参与贡献](#本地开发与参与贡献)

</div>

<div align="center">
  <img src="./assets/admin-ui.png" alt="wechat-rss-minimal 管理界面" width="760" />
</div>

---

## 为什么选它？

微信生态封闭，大量老旧开源方案已因接口失效、验证码或中转停服而不可用。本项目是 **2026 年 12 月从零设计的极简新方案**，核心思路是**用克制换稳定**：

| 维度 | 常见老方案 / 重量级方案 | wechat-rss-minimal |
|---|---|---|
| **可用性与链路** | 依赖第三方中转或搜狗微信，易失效 | **直连 `weread.qq.com`**，零第三方中转，2026.12 实测稳定 |
| **部署与资源** | 需 MySQL + 独立前端，或无头浏览器（高内存） | **纯 Python 单容器 + SQLite**，无 Playwright / Chromium，支持 Docker / Railway / `uvx` |
| **上手难度** | 配置繁琐、换 Cookie 要进容器敲命令 | **极简单页 `/admin/ui`**，粘贴文章链接即得 RSS，凭据与 Cookie 收纳在右上角设置中 |
| **阅读器友好** | 轮询可能直接触发上游抓取或静默报错 | **只读本地缓存（`ETag`/`304`）**，异常/过期显式熔断（`503`） |
| **历史文章抓取** | 暴力翻页拉历史，极易触发微信风控 | **仅抓最新 1 篇并定时持续累积**，大幅降低风控概率 |

### 核心特性

- **全文输出 & 干净排版**：自动提取 `#js_content` 正文、还原图片 `data-src` 并加 `referrerpolicy="no-referrer"`，输出规范 `mp.weixin.qq.com` 原文链接与真实发布时间（`+0800`）。
- **免搜索频控，全程网页管理**：直接粘贴 1 个或多个公众号文章链接（推荐含 `__biz=` 的长链，支持换行或空格分隔）或 `__biz` 即可一键生成 RSS（已存在自动去重返回现有链接，批量最多 50 个并支持导出 OPML）；右上角设置弹窗即可完成 `ADMIN_TOKEN` 连接与微信读书 Cookie 更新/续期，列表中也可为高频公众号单独设置抓取频率（`1h` / `2h` / `默认`）。
- **低风控拟人调度**：支持每轮随机乱序（Shuffle）、定时启动随机抖动（`SYNC_JITTER_MINUTES`）、偶发长停顿以及默认静默时段（`00:30-07:30`，可在设置中随时修改或留空），并支持仅对少数高频号提高轮询频次。
- **适配主流阅读器**：输出标准 RSS 2.0 与按分类分组的 OPML 2.0，开箱适配 Miniflux、FreshRSS、Follow、NetNewsWire 等。
- **默认安全**：容器非 root 运行、默认仅绑定 `127.0.0.1:8090`、未设 `ADMIN_TOKEN` 时自动禁用 `/admin/*`（纯内网自用可显式开启 `ALLOW_ANONYMOUS_ADMIN=true`）、日志自动脱敏 Cookie。

### 设计取舍与已知限制（请先了解）

> **仅追踪最新更新，不支持回溯历史文章**：
> 本项目通过微信读书 Cover 增量模式定时拉取每个公众号最新 1 篇文章（若单次推送多条，通常捕获最新主条），并保存在本地 SQLite 持续累积。
> - 如果你想**一次性导出某公众号过去几年的全部旧文**，本项目不适合你；
> - 如果你只想在 RSS 阅读器里**低风控、低内存、长期稳定地追更**，它刚好够用。
>
> **Cookie 保活**：`wr_skey` 会自动解析响应 `Set-Cookie` 续期；当长期凭证 `wr_rt` 失效时，`/health` 会返回 `503` 提醒，直接在 `/admin/ui` 粘贴新 Cookie 即可恢复（建议优先使用微信小号登录微信读书）。

<details>
<summary>常见问题（FAQ）</summary>

- **为什么部分公众号（尤其是高频媒体号）发文后延迟很久，甚至某些文章没抓到？**
  本项目的上游数据源是微信读书（`weread.qq.com`），微信读书本身会对微信公众号内容做异步收录与过滤：
  1. **内容类型过滤**：付费 / 会员试读文章、转载 / 非原创快讯、短图文（小绿书模式）、视频号卡片、音频或活动通知等，微信读书经常不会收录或不会更新到封面，因此即使手动点「抓一次」也会返回 0 新增；
  2. **上游同步延迟**：不同账号在微信读书里的同步优先级不同——更新规律的原创长文号通常几分钟到 1 小时内即可入库，而部分账号在微信读书侧缓存刷新较慢，可能延迟数小时。
  3. **如何快速确认**：直接在微信读书 App 或网页版搜该公众号，如果微信读书里本身就没有这篇新文章，就属于上游未收录/已过滤，并非本地抓取异常。

- **为什么单次推送多条或一天推送多次时，不是每条都能抓到？**
  微信读书 `/api/mp/cover` 接口每次只返回该号最新收录的 1 篇（通常是主条）。对一天多推的高频号，可以在 `/admin/ui` 列表中为该号单独调高抓取频率（如 `1h` / `2h`），减少同一天内主条被顶掉的概率；但次条及被微信读书过滤的推送仍无法覆盖。

- **刚添加公众号时只显示一串字符（如 `MzU1MDk3`），怎么变成真实名称？**
  单条添加公众号链接时，若已配置微信读书 Cookie，页面会自动尝试抓取最新 1 篇并同步真实公众号名称；若批量导入或暂时未抓到文章，会先用短 ID 占位，待首次同步成功后再自动替换为真实名称（也可随时在列表中点击「改名」手动修改）。

- **Cookie 大概多久过期？过期了怎么处理？**
  `wr_skey` 会通过响应头自动续期；当长期凭证 `wr_rt` 失效时，`/health` 会返回 `503`，管理台右上角也会标红提示，只需重新复制一次微信读书网页版 `Cookie` 粘贴保存即可恢复。

</details>

---

## 快速开始

提供 4 种启动方式，按你的环境选最顺手的一种即可：

### 方式一：单条 Docker 命令（最快，推荐）

预构建镜像已发布至 GHCR，同时支持 `linux/amd64` 与 `linux/arm64`（VPS / NAS / 树莓派均可直接运行）：

```bash
docker run -d --name wechat-rss-minimal \
  -p 127.0.0.1:8090:8090 \
  -e ADMIN_TOKEN=change-me \
  -v $(pwd)/data:/app/data \
  ghcr.io/arale917/wechat-rss-minimal:latest
```

> 默认已内置 `0.0.0.0:8090` 监听、`FEED_BASE_URL=http://127.0.0.1:8090` 和 `SYNC_INTERVAL_HOURS=6`；如需自定义，追加 `-e KEY=VALUE` 即可（完整变量见 [`.env.example`](./.env.example)）。

### 方式二：零服务器云端一键部署（Railway / Zeabur）

[![Deploy on Railway](https://railway.com/button.svg)](https://railway.app/new/template?template=https://github.com/arale917/wechat-rss-minimal&envs=ADMIN_TOKEN,FEED_BASE_URL)

- **Zeabur**：在 [Zeabur 控制台](https://zeabur.com/)选择「从 GitHub 仓库部署」并导入 `arale917/wechat-rss-minimal`（自动识别 `Dockerfile`）。

> **云端部署提醒**：
> 1. 务必挂载持久化卷到 `/app/data`（保存 SQLite 数据库与续期后的 Cookie）；
> 2. 在环境变量中设置 `ADMIN_TOKEN` 与 `FEED_BASE_URL=https://<你的云端域名>`；
> 3. 部署完成后直接访问 `https://<你的云端域名>/admin/ui` 完成 Cookie 配置与公众号导入，无需 SSH 进容器。

### 方式三：无 Docker 本地运行（`uvx` / `pip`）

需 Python 3.12+，一行直接启动：

```bash
# 使用 uvx（免手动建虚拟环境）
ADMIN_TOKEN=change-me uvx wechat-rss-minimal serve

# 或通过 pip 安装
pip install wechat-rss-minimal
ADMIN_TOKEN=change-me wechat-rss serve
```

### 方式四：Docker Compose（适合 NAS / 长期运维）

<details>
<summary>展开查看 Docker Compose 配置与启动命令</summary>

**1. 准备目录与配置**

```bash
mkdir -p wechat-rss-minimal/data && cd wechat-rss-minimal
curl -fsSLO https://raw.githubusercontent.com/arale917/wechat-rss-minimal/main/.env.example
cp .env.example .env
```

按需编辑 `.env`（常用项：`FEED_BASE_URL`、`ADMIN_TOKEN`、`SYNC_INTERVAL_HOURS`）。

**2. 创建 `docker-compose.yml` 并启动**

```yaml
services:
  wechat-rss-minimal:
    image: ghcr.io/arale917/wechat-rss-minimal:latest
    container_name: wechat-rss-minimal
    restart: unless-stopped
    env_file:
      - .env
    ports:
      - "127.0.0.1:8090:8090"
    volumes:
      - ./data:/app/data
```

```bash
docker compose up -d
# 后续更新到最新版本
docker compose pull && docker compose up -d
```

</details>

---

## 使用方式

### 1. 获取微信读书 Cookie

浏览器登录 [weread.qq.com](https://weread.qq.com/)，打开 DevTools → Network，复制任意 `weread.qq.com` 请求头中的完整 `Cookie`（需含 `wr_vid`、`wr_skey`，建议含 `wr_rt`）。

### 2. 打开网页管理台完成配置（推荐，全程免终端）

浏览器访问 `http://127.0.0.1:8090/admin/ui`（云端部署访问 `https://<你的域名>/admin/ui`）：

1. 首次打开填入 `ADMIN_TOKEN` 连接服务（自动保存在当前浏览器 `localStorage`，下次打开免重输；纯局域网自用也可在 `.env` 设置 `ALLOW_ANONYMOUS_ADMIN=true` 免密直连）；
2. 点击右上角 `Cookie` 状态或「设置」，粘贴微信读书 Cookie 并保存（设置弹窗中也可随时调整默认抓取间隔、静默时段与 RSS 标题前缀，保存即热生效）；
3. **直接生成 RSS（单条 / 批量合一）**：在主输入框粘贴 1 个或多个微信文章链接 / `__biz`（支持**换行或空格分隔**，单次最多 50 个），点击「生成 RSS 链接」——已存在的公众号会自动返回现有链接，批量提交后可直接「导出本次 OPML」；
4. 在下方「已订阅公众号」列表可随时搜索、改名、按公众号单独调整抓取频率、复制 RSS 或「导出全部 OPML」导入阅读器。

<details>
<summary>通过 CLI 操作（可选，展开查看）</summary>

```bash
# 写入 Cookie 并查看状态（docker run / docker compose 通用）
docker exec -i wechat-rss-minimal /app/.venv/bin/wechat-rss auth set --cookie-file /dev/stdin < /tmp/weread_cookie.txt
docker exec wechat-rss-minimal /app/.venv/bin/wechat-rss auth status

# 批量导入与手动同步
docker exec wechat-rss-minimal /app/.venv/bin/wechat-rss import /app/data/accounts.txt --dry-run
docker exec wechat-rss-minimal /app/.venv/bin/wechat-rss import /app/data/accounts.txt
docker exec wechat-rss-minimal /app/.venv/bin/wechat-rss sync
```

</details>

---

## 常用端点

| 路径 | 说明 |
|---|---|
| `GET /feed/{slug}.xml` | 单公众号全文 RSS 2.0（支持 `ETag` / `304`） |
| `GET /opml.xml` | 全量 OPML 2.0（按分类分组，可直接导入阅读器） |
| `GET /health` | 健康检查（正常 `200`，Cookie 过期或限流熔断返回 `503`） |
| `GET /admin/ui` | 极简管理页（粘贴链接一键生成 RSS、批量 ≤50 导 OPML、右上角管理 Cookie） |

---

## Roadmap

- [x] 直连微信读书 Cover 增量抓取 + 全文 HTML 清洗
- [x] 极简单页管理台 `/admin/ui`（单条/批量合一生成 RSS、导出 OPML、右上角设置弹窗管理 Cookie）
- [x] 多形态部署（Docker 多架构镜像、Railway / Zeabur 云端部署、PyPI / `uvx`）
- [ ] **网页端订阅清单与按需勾选导出 OPML**：在页面展示已有公众号清单，支持勾选任意子集一键下载自定义 OPML
- [ ] Cookie 过期通知（Webhook / Telegram / 邮件）

---

## 本地开发与参与贡献

欢迎提 Issue 反馈问题、建议新特性，或直接提交 PR 一起完善它。

```bash
git clone https://github.com/arale917/wechat-rss-minimal.git
cd wechat-rss-minimal
cp .env.example .env
uv sync
uv run pytest -v
uv run wechat-rss serve
```

---

## 安全提示与免责声明

- **请勿将无保护的 `/admin/*` 暴露至公网**。如需通过反向代理对外分享 RSS，仅放行 `/feed/` 与 `/opml.xml`，拦截 `/admin/*`（或为 `/admin/*` 配置强 `ADMIN_TOKEN` + Cloudflare Access）。
- 请勿提交 `.env`、`data/` 或任何包含 Cookie 的文件到仓库。
- 本项目仅供个人学习与自托管 RSS 阅读使用，请遵守相关平台服务条款，合理控制抓取频率，切勿用于高频采集或商业用途。

## License

[MIT](./LICENSE)
